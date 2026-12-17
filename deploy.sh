#!/bin/sh
set -eu

if ! command -v helm >/dev/null 2>&1; then
    printf '%s\n' 'A telepítéshez a Helm szükséges.' >&2
    exit 1
fi

project_dir=$(CDPATH='' cd "$(dirname "$0")" && pwd)
release=webapp
namespace=dhp3j5

case "${1:-deploy}" in
    deploy)
        if [ "$#" -gt 0 ]; then
            shift
        fi
        if kubectl auth can-i create namespaces --quiet; then
            set -- --create-namespace "$@"
        fi
        helm upgrade --install "$release" "$project_dir/helm/webapp" \
            --namespace "$namespace" --reset-values "$@"
        helm status "$release" --namespace "$namespace"
        ;;
    uninstall)
        shift
        helm uninstall "$release" --namespace "$namespace" "$@"
        ;;
    *)
        printf '%s\n' 'Használat: ./deploy.sh [deploy|uninstall] [Helm-kapcsolók]' >&2
        exit 2
        ;;
esac
