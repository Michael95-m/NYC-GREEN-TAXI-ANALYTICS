# Run from the repo root: source scripts/load_env.sh
# Export .env values so Python and dbt can read them.
if [ ! -f .env ]; then
    printf '%s\n' 'Missing .env. Run this helper from the repo root.' >&2
    return 1
fi

set -a
if source ./.env; then
    set +a
    printf '%s\n' 'Environment loaded.'
else
    set +a
    return 1
fi
