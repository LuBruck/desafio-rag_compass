#!/usr/bin/env bash
# Monta infra/build/assistente, o conteúdo do .zip da função horizonte-assistente.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
destino=infra/build/assistente
limite_bytes=250000000 # limite da Lambda para o pacote descompactado

rm -rf "$destino"
mkdir -p "$destino"
uv pip install --target "$destino" --link-mode copy \
  --python-platform x86_64-manylinux_2_28 --python-version 3.12 --only-binary :all: \
  -c requirements.txt pandas scikit-learn fastparquet
find "$destino" -type d \( -name tests -o -name __pycache__ \) -prune -exec rm -rf {} +

mkdir -p "$destino/src/lambda_assistente"
cp src/{__init__,config,indexacao,busca,resposta}.py "$destino/src/"
cp src/lambda_assistente/{handler,leitura,geracao}.py "$destino/src/lambda_assistente/"

tamanho="$(du -sb "$destino" | cut -f1)"
echo "pacote: $tamanho bytes"
if [ "$tamanho" -ge "$limite_bytes" ]; then
  echo "pacote acima do limite de $limite_bytes bytes" >&2
  exit 1
fi
