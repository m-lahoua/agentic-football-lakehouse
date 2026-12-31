#!/bin/sh
set -eu

# Hadoop's Unix login requires a passwd entry for an arbitrary host UID.
case "$DEV_UID" in
    ''|*[!0-9]*) exit 1 ;;
esac
[ "$DEV_UID" -gt 0 ]
if ! getent passwd "$DEV_UID" >/dev/null; then
    printf 'lakehouse-%s:x:%s:0:Spark development user:/var/tmp:/bin/sh\n' "$DEV_UID" "$DEV_UID" >> /etc/passwd
fi

# The official Spark image's Ubuntu Python is 3.10. Spark Connect requires the
# worker and client to use the same Python minor version for Python UDFs.
python_version=3.14.11
release=20261215
architecture=$(uname -m)
case "$architecture" in
    x86_64) digest=af8720bd1e0d71d84f3da6cbf0d8ac93fc1bc381e868f173c880a3f134bd0b19 ;;
    aarch64) digest=0d5e1d3b73331d78d11d2d8653f20fb6efb1ac2fac62845cd7fdd87dc2da2758 ;;
    *) printf 'No pinned Python build for %s\n' "$architecture" >&2; exit 1 ;;
esac
cache="/var/tmp/cpython-$python_version-$release-$architecture"
export PYSPARK_PYTHON="$cache/bin/python3.14"
if [ ! -x "$PYSPARK_PYTHON" ]; then
    (
        archive="cpython-$python_version+$release-$architecture-unknown-linux-gnu-install_only_stripped.tar.gz"
        staging=$(mktemp -d /var/tmp/.spark-python.XXXXXXXX)
        trap 'rm -rf -- "$staging"' EXIT
        curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 --max-time 120 \
            "https://github.com/astral-sh/python-build-standalone/releases/download/$release/$archive" \
            --output "$staging/python.tar.gz"
        printf '%s  %s\n' "$digest" "$staging/python.tar.gz" | sha256sum --check
        mkdir "$staging/runtime"
        tar -xzf "$staging/python.tar.gz" --strip-components=1 --no-same-owner -C "$staging/runtime"
        mv -T "$staging/runtime" "$cache"
    )
fi
setpriv --reuid="$DEV_UID" --regid=0 --clear-groups "$PYSPARK_PYTHON" -c \
    'import platform, sys; sys.exit(0 if platform.python_version() == sys.argv[1] else "Unexpected Python: " + sys.version)' \
    "$python_version"
exec setpriv --reuid="$DEV_UID" --regid=0 --clear-groups /opt/entrypoint.sh "$@"
