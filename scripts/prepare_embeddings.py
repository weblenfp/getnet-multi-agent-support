"""Acquire the FastEmbed model into the cache layout used by this image."""
import shutil
import tarfile
import urllib.error
import urllib.request
from pathlib import Path


MODEL = 'paraphrase-multilingual-MiniLM-L12-v2'
ARCHIVE_URL = f'https://storage.googleapis.com/qdrant-fastembed/fast-{MODEL}.tar.gz'
HF_BASE = f'https://huggingface.co/Qdrant/{MODEL}-onnx-Q/resolve/main'
CACHE = Path('/opt/embeddings')
STAGING = Path('/tmp/fastembed-mirror')
ARCHIVE = Path('/tmp/fast-paraphrase-multilingual-MiniLM-L12-v2.tar.gz')
# Hugging Face cache snapshots use a 40-character revision reference.
REVISION = '0000000000000000000000000000000000000001'
REPO = CACHE / f'models--Qdrant--{MODEL}-onnx-Q'


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={'User-Agent': 'getnet-support-docker-build/1.0'})
    with urllib.request.urlopen(request, timeout=180) as response, destination.open('wb') as output:
        shutil.copyfileobj(response, output)


def copy_model(source: Path) -> None:
    snapshot = REPO / 'snapshots' / REVISION
    snapshot.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        destination = snapshot / item.name
        if item.is_dir():
            shutil.copytree(item, destination, dirs_exist_ok=True)
        else:
            shutil.copy2(item, destination)
    refs = REPO / 'refs'
    refs.mkdir(parents=True, exist_ok=True)
    (refs / 'main').write_text(REVISION, encoding='utf-8')


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    STAGING.mkdir(parents=True, exist_ok=True)
    try:
        print(f'Downloading official Qdrant GCS archive: {ARCHIVE_URL}')
        download(ARCHIVE_URL, ARCHIVE)
        with tarfile.open(ARCHIVE, 'r:gz') as bundle:
            bundle.extractall(STAGING, filter='data')
        model_file = next(STAGING.rglob('model_optimized.onnx'), None)
        if model_file is None:
            raise RuntimeError('GCS archive does not contain model_optimized.onnx')
        copy_model(model_file.parent)
        return
    except (OSError, RuntimeError, tarfile.TarError, urllib.error.URLError) as error:
        print(f'GCS mirror unavailable ({error}); using official Qdrant model files')

    direct = Path('/tmp/fastembed-direct')
    direct.mkdir(parents=True, exist_ok=True)
    for filename in ('config.json', 'model_optimized.onnx', 'tokenizer.json',
                     'tokenizer_config.json', 'special_tokens_map.json'):
        download(f'{HF_BASE}/{filename}', direct / filename)
    copy_model(direct)


if __name__ == '__main__':
    main()
