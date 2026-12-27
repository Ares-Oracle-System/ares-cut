"""Compare minified UTF-8 payloads. Optional offline ByteLevel BPE counter."""
import argparse
import json
from pathlib import Path

from arescut import compile_job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("--bpe", type=Path, help="local directory with vocab.json and merges.txt")
    opt = parser.parse_args()
    counter = None
    if opt.bpe:
        from tokenizers import ByteLevelBPETokenizer
        counter = ByteLevelBPETokenizer(str(opt.bpe/"vocab.json"), str(opt.bpe/"merges.txt"))
    job = compile_job(opt.brief)
    sample = Path(__file__).resolve().parents[1]/"examples"/"decision.json"
    for name, data in [("plan", job.summary()), ("summary", job.compact()),
                       ("sample_decision", json.loads(sample.read_text(encoding="utf-8")))]:
        value = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        report = {"payload": name, "bytes": len(value.encode("utf-8"))}
        if counter:
            report["bpe_units"] = len(counter.encode(value).ids)
        print(json.dumps(report))


if __name__ == "__main__":
    main()
