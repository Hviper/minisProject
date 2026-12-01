#!/usr/bin/env python3
import argparse
import base64
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

PROVIDERS = ('白羊', 'Dasho', 'Sakura')
GROUP_TYPES = {'selector', 'urltest'}
NODE_TYPES = {'vless', 'trojan', 'shadowsocks', 'tuic', 'hysteria2'}
MAIN = '🚀 节点选择'
US = '🇺🇸 美国节点'
ALL = '♻️ 自动选择 (全部)'
US_AUTO = '♻️ 自动选择 (美国)'
US_LABEL = re.compile(r'🇺🇸|美国|西美|\b(?:US|USA|United States)\b', re.I)
INFO_LABEL = re.compile(r'^(?:剩余流量|套餐到期)\s*[:：]')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def trojan_node(line):
    url = urlsplit(line)
    query = parse_qs(url.query, keep_blank_values=True, strict_parsing=True)
    require(url.scheme == 'trojan' and url.hostname and url.port and url.username
            and url.fragment and url.password is None and not url.path
            and query.keys() <= {'allowInsecure', 'peer', 'sni'}
            and all(len(values) == 1 for values in query.values()),
            'Unsupported Sakura share-link fields')
    insecure = query.get('allowInsecure', ['0'])[0]
    require(insecure in {'0', '1'}, 'Unsupported Sakura TLS flag')
    peer = query.get('peer', [''])[0]
    sni = query.get('sni', [''])[0]
    require(not (peer and sni and peer != sni), 'Conflicting Sakura TLS names')
    tls = {'enabled': True, 'insecure': insecure == '1'}
    if sni or peer:
        tls['server_name'] = sni or peer
    return {'type': 'trojan', 'tag': unquote(url.fragment), 'server': url.hostname,
            'server_port': url.port, 'password': unquote(url.username), 'tls': tls}


def read_nodes(path, provider):
    raw = Path(path).read_bytes().strip()
    if raw.startswith(b'{'):
        entries = json.loads(raw)['outbounds']
        require(all(node['type'] in NODE_TYPES | GROUP_TYPES | {'direct', 'block'}
                    for node in entries), 'Unsupported subscription outbound type')
        nodes = [node for node in entries if node['type'] in NODE_TYPES]
    else:
        require(provider == 'Sakura', 'Unexpected subscription format')
        encoded = b''.join(raw.split())
        text = base64.b64decode(encoded + b'=' * (-len(encoded) % 4), validate=True).decode()
        nodes = [trojan_node(line.strip()) for line in text.splitlines() if line.strip()]
    prefix = provider + ' | '
    for node in nodes:
        tag = node['tag'].strip().removeprefix(prefix)
        require(tag and node['server'] and type(node['server_port']) is int
                and 0 < node['server_port'] <= 65535 and not node.get('detour'),
                'Invalid node or provider-specific outbound dependency')
        node['tag'] = prefix + tag
    return [node for node in nodes if not INFO_LABEL.match(node['tag'].removeprefix(prefix))]


def provider_for(tag):
    prefix, _, _ = tag.partition(' | ')
    return prefix if prefix in PROVIDERS else None


def merge(base, pools):
    outbounds = base['outbounds']
    old_managed = {node['tag']: node for node in outbounds
                   if node['type'] in NODE_TYPES and provider_for(node['tag'])}
    active_old = Counter(provider_for(tag) for tag in old_managed
                         if not INFO_LABEL.match(tag.split(' | ', 1)[1]))
    for provider, nodes in pools.items():
        require(active_old[provider] and len(nodes) * 4 >= active_old[provider] * 3,
                f'{provider}: subscription would remove more than 25% of nodes')
    protected = [node for node in outbounds if node['tag'] not in old_managed]
    tags = {node['tag'] for node in protected + base.get('endpoints', [])}
    replacements = {}
    for nodes in pools.values():
        for node in nodes:
            tag = node['tag']
            require(tag not in tags and tag not in replacements, 'Duplicate outbound tag')
            replacements[tag] = node
    group_members = {f'♻️ 自动选择 ({provider})': [node['tag'] for node in nodes]
                     for provider, nodes in pools.items()}
    us = [tag for tag in replacements if US_LABEL.search(tag)]
    require(us, 'No US nodes in subscriptions')
    group_members.update({MAIN: list(replacements), ALL: list(replacements), US: us, US_AUTO: us})
    groups = {node['tag'] for node in protected if node['type'] in GROUP_TYPES}
    require(group_members.keys() <= groups, 'Expected selector or URLTest is missing')
    for node in protected:
        tag = node['tag']
        if node['type'] not in GROUP_TYPES:
            continue
        refs = node['outbounds']
        keep = tags | set(group_members.get(tag, []))
        refs = [ref for ref in refs if ref in keep]
        refs = list(dict.fromkeys(refs + group_members.get(tag, [])))
        require(refs and node.get('default', refs[0]) in refs, 'Empty group or missing default')
        node['outbounds'] = refs
    merged = [replacements.pop(node['tag']) if node['tag'] in old_managed else node
              for node in outbounds if node['tag'] not in old_managed or node['tag'] in replacements]
    base['outbounds'] = merged + list(replacements.values())
    return len(us)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('base')
    parser.add_argument('output')
    parser.add_argument('subscriptions', nargs=3)
    args = parser.parse_args()
    try:
        pools = {provider: read_nodes(path, provider)
                 for provider, path in zip(PROVIDERS, args.subscriptions, strict=True)}
        base = json.loads(Path(args.base).read_text())
        us_count = merge(base, pools)
        with Path(args.output).open('x') as output:
            json.dump(base, output, ensure_ascii=False, indent=2)
            output.write('\n')
        print('Node counts:', {provider: len(nodes) for provider, nodes in pools.items()}, 'US:', us_count)
    except (ValueError, TypeError, AttributeError, KeyError, OSError) as exc:
        print(f'Merge refused ({type(exc).__name__}). Check subscription format and existing groups.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
