
#!/usr/bin/env python3

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request


API = "https://api.github.com"


def github_api(url):
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-folder-downloader"
        }
    )
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(
            f"GitHub API error {e.code}: {e.read().decode(errors='replace')}"
        )


def parse_url(url, branch_override=None):
    parsed = urllib.parse.urlparse(url)
    parts = parsed.path.strip("/").split("/")

    if len(parts) < 4 or parts[2] not in ("tree", "blob"):
        raise ValueError("URL de GitHub no válida. Usa una URL /tree/ o /blob/.")

    owner, repo = parts[0], parts[1]
    ref = branch_override or parts[3]
    folder = "/".join(parts[4:]) if len(parts) > 4 else ""

    return owner, repo.removesuffix(".git"), ref, folder


def download_folder(owner, repo, ref, folder, destination, token=None):
    headers_url = (
        f"{API}/repos/{owner}/{repo}/git/trees/"
        f"{urllib.parse.quote(ref, safe='')}?recursive=1"
    )

    req = urllib.request.Request(
        headers_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-folder-downloader"
        }
    )

    if token:
        req.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(req) as response:
            tree_data = json.loads(response.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"No se pudo obtener el árbol: HTTP {e.code}")

    if tree_data.get("truncated"):
        raise RuntimeError("El árbol supera el límite de GitHub API.")

    folder = folder.strip("/")
    prefix = folder + "/" if folder else ""

    entries = [
        item for item in tree_data["tree"]
        if item["type"] == "blob"
        and item["path"].startswith(prefix)
    ]

    if not entries:
        raise RuntimeError(f"No se encontraron archivos en: {folder}")

    os.makedirs(destination, exist_ok=True)

    for item in entries:
        relative_path = item["path"][len(prefix):]
        if not relative_path:
            continue

        output_path = os.path.join(destination, relative_path)
        os.makedirs(os.path.dirname(output_path) or destination, exist_ok=True)

        blob_url = f"{API}/repos/{owner}/{repo}/git/blobs/{item['sha']}"

        blob_req = urllib.request.Request(
            blob_url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "github-folder-downloader"
            }
        )

        if token:
            blob_req.add_header("Authorization", f"Bearer {token}")

        with urllib.request.urlopen(blob_req) as response:
            blob = json.loads(response.read())

        content = base64.b64decode(blob["content"])

        with open(output_path, "wb") as f:
            f.write(content)

        print(f"[OK] {relative_path}")

    print(f"\nDescargados {len(entries)} archivos en: {destination}")


def main():
    parser = argparse.ArgumentParser(
        description="Descarga una subcarpeta de un repositorio GitHub."
    )

    parser.add_argument("url", help="URL de la carpeta en GitHub")
    parser.add_argument("-o", "--output", help="Directorio de destino")
    parser.add_argument(
        "-b", "--branch",
        help="Sobrescribir la rama indicada en la URL"
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("GITHUB_TOKEN"),
        help="Token de GitHub (opcional). También admite GITHUB_TOKEN."
    )

    args = parser.parse_args()

    try:
        owner, repo, ref, folder = parse_url(args.url, args.branch)

        destination = args.output or os.path.basename(folder or repo)

        print(f"Repositorio: {owner}/{repo}")
        print(f"Rama/ref:    {ref}")
        print(f"Carpeta:     {folder or '/'}")
        print(f"Destino:     {destination}\n")

        download_folder(
            owner, repo, ref, folder, destination, args.token
        )

    except Exception as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

