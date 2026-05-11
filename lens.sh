#!/bin/bash

IMAGE_NAME="tw-lens"
PORT=8000
ENABLE_LIVERELOAD=1

#AUTH_TOKEN="add your token here, or source from .env"
#CT0="add your ct0 secret here, or source from .env"
#TW_LENS_API_KEY="add your api key here, or source from .env"

# Action Flags
DO_BUILD=0
DO_RUN=0

show_help() {
    cat << EOF
Usage: ./lens.sh [OPTIONS]

A unified script to build and run the X Timeline API container.

Options:
  --help        Display this help message and exit
  --build       Build the Docker container with cache invalidation
  --run         Run the container
  --port <num>  Customize the external port mapped to the host (default: 8000)

Examples:
  ./lens.sh --build --run
  ./lens.sh --run --port 8080
EOF
}

# if no arguments are passed, show help and exit
if [[ $# -eq 0 ]]; then
    show_help
    exit 0
fi

# -- parse command line arguments
while [[ "$#" -gt 0 ]]; do
    case $1 in
        --help)
            show_help
            exit 0
            ;;
        --build)
            DO_BUILD=1
            ;;
        --run)
            DO_RUN=1
            ;;
        --port)
            if [[ -n "$2" && "$2" =~ ^[0-9]+$ ]]; then
                PORT="$2"
                shift # consume the port number argument
            else
                echo "Error: --port requires a valid numeric argument."
                exit 1
            fi
            ;;
        *)
            echo "Error: Unknown parameter passed: $1"
            show_help
            exit 1
            ;;
    esac
    shift # consume the processed argument
done

# -- execute Build
if [[ $DO_BUILD -eq 1 ]]; then
    echo "[*] Building Docker image: ${IMAGE_NAME}..."
    docker build --build-arg CACHEBUST=$(date +%s) -t "$IMAGE_NAME" .
fi

# -- execute Run
if [[ $DO_RUN -eq 1 ]]; then
    if [[ -z "$AUTH_TOKEN" || -z "$CT0" ]]; then
        echo "[!] Error: AUTH_TOKEN or CT0 missing."
        exit -1
    fi

    # destroy existing container to prevent naming collisions
    if docker ps -a --format '{{.Names}}' | grep -Eq "^${IMAGE_NAME}\$"; then
        echo "[*] Removing existing container '${IMAGE_NAME}'..."
        docker rm -f "$IMAGE_NAME" > /dev/null
    fi

    echo "[*] Starting container on port ${PORT}..."
    
    # enable livereload
    if [[ $ENABLE_LIVERELOAD -eq 1 ]]; then
        echo "[*] Enabling livereload..."
        LIVERELOAD_MNT="-v $(pwd)/main.py:/app/main.py"
    else
        LIVERELOAD_MNT=""
    fi

    docker run -d \
      --name "$IMAGE_NAME" \
      -p "${PORT}:8000" \
      -e AUTH_TOKEN="${AUTH_TOKEN}" \
      -e CT0="${CT0}" \
      -e TW_LENS_API_KEY="${TW_LENS_API_KEY}" \
      -v "$(pwd)/main.py:/app/main.py" \
      "$LIVERELOAD_MNT" \
      "$IMAGE_NAME"

    echo "[*] Done. Check logs with: docker logs -f ${IMAGE_NAME}"
fi
