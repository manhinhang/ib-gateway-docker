#!/bin/bash
set -euo pipefail

IBC_VERSION_JSON_URL="${IBC_VERSION_JSON_URL:-https://api.github.com/repos/IbcAlpha/IBC/releases}"
IBC_LATEST_RELEASE_URL="${IBC_LATEST_RELEASE_URL:-https://github.com/IbcAlpha/IBC/releases/latest}"

MODE="${1:-}"
if [ "$#" -ne 1 ]; then
    echo "usage: $0 <--ver|--asset-url|--github-output>" >&2
    exit 1
fi

case "$MODE" in
    --ver|--asset-url|--github-output) ;;
    *)
        echo "usage: $0 <--ver|--asset-url|--github-output>" >&2
        exit 1
        ;;
esac

if [ "$MODE" = "--github-output" ]; then
    : "${GITHUB_OUTPUT:?GITHUB_OUTPUT must be set}"
fi

IBC_VER=""
IBC_ASSET_URL=""

curl_args=(
    -fsSL
    --retry 3
    --retry-delay 2
    -H "Accept: application/vnd.github+json"
)
if [ -n "${GITHUB_TOKEN:-}" ]; then
    curl_args+=(-H "Authorization: Bearer ${GITHUB_TOKEN}")
fi

if RELEASES_JSON="$(curl "${curl_args[@]}" "$IBC_VERSION_JSON_URL")"; then
    RELEASE_OBJ="$(printf '%s' "$RELEASES_JSON" | jq -c '[.[] | select(.draft == false and .prerelease == false and ([.assets[].name | startswith("IBCLinux")] | any))][0] // empty')"
    if [ -n "$RELEASE_OBJ" ]; then
        IBC_VER="$(printf '%s' "$RELEASE_OBJ" | jq -r '.name // empty')"
        IBC_ASSET_URL="$(printf '%s' "$RELEASE_OBJ" | jq -r '[.assets[] | select(.name | startswith("IBCLinux")) | .browser_download_url][0] // empty')"
    fi
else
    echo "Warning: GitHub API request to ${IBC_VERSION_JSON_URL} failed; falling back to ${IBC_LATEST_RELEASE_URL}" >&2
fi

if [ -z "$IBC_VER" ] || [ "$IBC_VER" = "null" ] || [ -z "$IBC_ASSET_URL" ] || [ "$IBC_ASSET_URL" = "null" ]; then
    echo "Resolving IBC release via redirect fallback: ${IBC_LATEST_RELEASE_URL}" >&2
    IBC_VER=""
    IBC_ASSET_URL=""
    EFFECTIVE_URL="$(curl -fsSLI --retry 3 --retry-delay 2 -o /dev/null -w '%{url_effective}' "$IBC_LATEST_RELEASE_URL" || true)"
    case "$EFFECTIVE_URL" in
        */releases/tag/*)
            TAG="${EFFECTIVE_URL##*/}"
            for VER in "$TAG" "${TAG%%-*}"; do
                CANDIDATE="https://github.com/IbcAlpha/IBC/releases/download/${TAG}/IBCLinux-${VER}.zip"
                if curl -fsSLI --retry 3 --retry-delay 2 -o /dev/null "$CANDIDATE"; then
                    IBC_VER="$VER"
                    IBC_ASSET_URL="$CANDIDATE"
                    break
                fi
            done
            ;;
    esac
fi

if [ -z "$IBC_VER" ] || [ "$IBC_VER" = "null" ] || [ -z "$IBC_ASSET_URL" ] || [ "$IBC_ASSET_URL" = "null" ]; then
    echo "ERROR: could not resolve latest IBC version and Linux release asset URL" >&2
    exit 1
fi

case "$MODE" in
    --ver)
        printf '%s\n' "$IBC_VER"
        ;;
    --asset-url)
        printf '%s\n' "$IBC_ASSET_URL"
        ;;
    --github-output)
        {
            printf 'ibc-ver=%s\n' "$IBC_VER"
            printf 'ibc-asset-url=%s\n' "$IBC_ASSET_URL"
        } >> "$GITHUB_OUTPUT"
        ;;
esac
