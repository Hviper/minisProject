#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${SUB_BAIYANG:?missing SUB_BAIYANG}" "${SUB_DASHO:?missing SUB_DASHO}" "${SUB_SAKURA:?missing SUB_SAKURA}"
if [[ ${PUBLISH:-false} == true ]]; then
  : "${GH_TOKEN:?missing SINGBOX_GIST_TOKEN}"
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
id=a004b926c376dda1d5661be09c2c8731
file=singbox_config_sidestore.json
for name in BAIYANG DASHO SAKURA; do
  var=SUB_$name
  if ! curl -fLsS --proto '=https' --max-time 50 --user-agent sing-box/1.14.4 \
    --output "$work/$name" "${!var}" 2>"$work/download.log"; then
    echo "Subscription fetch failed: $name" >&2
    exit 1
  fi
done
raw="https://gist.githubusercontent.com/Hviper/$id/raw"
if [[ ${PUBLISH:-false} == true ]]; then
  base=$(gh api "gists/$id" --jq '.history[0].version')
  raw="$raw/$base"
fi
curl -fLsS --max-time 45 "$raw/$file" -o "$work/base.json"
python3 scripts/sync_nodes.py "$work/base.json" "$work/merged.json" "$work/BAIYANG" "$work/DASHO" "$work/SAKURA"
archive=sing-box-1.14.4-linux-amd64-musl
curl -fLsS --max-time 55 "https://github.com/SagerNet/sing-box/releases/download/v1.14.4/$archive.tar.gz" -o "$work/release.tar.gz"
tar xzf "$work/release.tar.gz" -C "$work"
if ! "$work/$archive/sing-box" check -c "$work/merged.json" >"$work/check.log" 2>&1; then
  echo 'Merged configuration failed sing-box validation.' >&2
  exit 1
fi
jq -S . "$work/base.json" > "$work/base.sorted"
jq -S . "$work/merged.json" > "$work/merged.sorted"
if cmp -s "$work/base.sorted" "$work/merged.sorted"; then
  echo 'Configuration unchanged.'
  exit 0
fi
if [[ ${PUBLISH:-false} != true ]]; then
  echo 'Dry run passed. Gist unchanged.'
  exit 0
fi
if [[ $(gh api "gists/$id" --jq '.history[0].version') != "$base" ]]; then
  echo 'Gist changed during sync. Retry with latest base.' >&2
  exit 1
fi
jq -n --arg name "$file" --rawfile body "$work/merged.json" '{files:{($name):{content:$body}}}' > "$work/patch.json"
if ! revision=$(gh api -X PATCH "gists/$id" --input "$work/patch.json" --jq '.history[0].version' 2>"$work/publish.log"); then
  echo 'Gist publish failed.' >&2
  exit 1
fi
curl -fLsS --retry 2 --max-time 30 "https://gist.githubusercontent.com/Hviper/$id/raw/$revision/$file" -o "$work/published.json"
jq -S . "$work/published.json" > "$work/published.sorted"
cmp -s "$work/merged.sorted" "$work/published.sorted"
echo "Published and verified Gist revision $revision."
