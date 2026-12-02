import copy
import gzip
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

EPG_SOURCES = [
    "https://epgshare01.online/epgshare01/epg_ripper_BR1.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_BR2.xml.gz",
    "https://www.open-epg.com/files/brazil.xml.gz",
]

OUTPUT_FILE = Path("epg.xml.gz")
HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    return gzip.decompress(data) if url.endswith(".gz") else data


def main() -> None:
    mapping: dict[str, str] = json.loads(Path("mapping.json").read_text(encoding="utf-8"))

    source_to_providers: dict[str, list[str]] = defaultdict(list)
    for prov_id, src_id in mapping.items():
        source_to_providers[src_id].append(prov_id)

    out_tv = ET.Element("tv", {"generator-info-name": "custom-xtream-epg"})
    seen_channels: set[str] = set()
    seen_programmes: set[tuple[str, str]] = set()

    for url in EPG_SOURCES:
        try:
            root = ET.fromstring(fetch_bytes(url))
        except Exception as err:
            print(f"Aviso: falha ao baixar {url}: {err}")
            continue

        for ch in root.findall("channel"):
            src_id = (ch.attrib.get("id") or "").strip()
            if src_id not in source_to_providers:
                continue
            for prov_id in source_to_providers[src_id]:
                if prov_id in seen_channels:
                    continue
                cloned_ch = copy.deepcopy(ch)
                cloned_ch.set("id", prov_id)
                out_tv.append(cloned_ch)
                seen_channels.add(prov_id)

        for prog in root.findall("programme"):
            src_id = (prog.attrib.get("channel") or "").strip()
            if src_id not in source_to_providers:
                continue
            start = prog.attrib.get("start", "")
            for prov_id in source_to_providers[src_id]:
                key = (prov_id, start)
                if key in seen_programmes:
                    continue
                cloned_prog = copy.deepcopy(prog)
                cloned_prog.set("channel", prov_id)
                out_tv.append(cloned_prog)
                seen_programmes.add(key)

    if not seen_channels:
        print("Erro: nenhum canal foi gerado; abortando para preservar o EPG anterior.")
        sys.exit(1)

    xml_bytes = ET.tostring(out_tv, encoding="utf-8", xml_declaration=True)
    with gzip.open(OUTPUT_FILE, "wb", compresslevel=6) as f:
        f.write(xml_bytes)

    print(f"EPG gerado: {len(seen_channels)} canais, {len(seen_programmes)} programas.")


if __name__ == "__main__":
    main()