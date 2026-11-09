"""Preserve a completed offline scoring run, including immutable retrieval evidence."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[3]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--scoring-run',type=Path,required=True);args=parser.parse_args()
    out=args.scoring_run.resolve();assert out.is_relative_to(ROOT/'benchmarks/results/hybrid-v1-scoring')
    assert (out/'verification.json').is_file() and not (out/'failure.txt').exists()
    name=f'hybrid-v1-scored-{out.name}';archive=ROOT/'benchmarks/artifacts'/f'{name}.tar.gz'
    sidecar=archive.with_name(name+'.sha256');assert not archive.exists() and not sidecar.exists()
    folders=[out,ROOT/'benchmarks/results/hybrid-v1-scoring/20261109T173040737909Z',
        ROOT/'benchmarks/results/hybrid-v1/20261109T164821038655Z',
        ROOT/'benchmarks/results/fresh-v2-defaults-vs-reference/20261109T151845030197Z',
        ROOT/'benchmarks/reviews/fresh-v2-20261109T151845030197Z',
        ROOT/'benchmarks/reviews/hybrid-v1-20261109T164821038655Z']
    files={p for folder in folders for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    files|={p for p in (ROOT/'benchmarks/diagnostics/hybrid_v1').glob('*') if p.is_file()}
    for path in ('benchmarks/diagnostics/fresh_v2/score_review.py','benchmarks/diagnostics/fresh_v2/test_score_review.py',
        'benchmarks/faa_questions_fresh_v2.json','benchmarks/hybrid-candidate-design-20261109.md',
        'benchmarks/hybrid-candidate-preliminary-20261109.md','benchmarks/hybrid-candidate-judged-results-20261109.md',
        'benchmarks/README.md','docs/work-log/2026-11-09.md','AGENTS.md','overview.md','pyproject.toml','uv.lock',
        'benchmarks/artifacts/hybrid-v1-20261109T164821038655Z.tar.gz','benchmarks/artifacts/hybrid-v1-20261109T164821038655Z.sha256'):
        files.add(ROOT/path)
    assert all(p.suffix.lower() not in ('.pdf','.onnx','.safetensors','.bin','.pyc') for p in files)
    index=out/'artifact-index.json'
    index.write_text(json.dumps(dict(archive=str(archive.relative_to(ROOT)),external_checksums=str(sidecar.relative_to(ROOT)),
        files={str(p.relative_to(ROOT)):sha(p) for p in sorted(files) if p!=index}),indent=2)+'\n');files.add(index)
    checksums=''.join(f'{sha(p)}  {p.relative_to(ROOT)}\n' for p in sorted(files))
    with tarfile.open(archive,'x:gz') as tar:
        for p in sorted(files):tar.add(p,arcname=str(p.relative_to(ROOT)),recursive=False)
        data=checksums.encode();info=tarfile.TarInfo('SHA256SUMS');info.size=len(data);tar.addfile(info,io.BytesIO(data))
    with tarfile.open(archive) as tar:
        remaining={str(p.relative_to(ROOT)):sha(p) for p in files}
        for m in tar.getmembers():
            assert m.isfile() and not m.name.startswith('/') and '..' not in Path(m.name).parts
            data=tar.extractfile(m).read()
            if m.name=='SHA256SUMS':assert data.decode()==checksums
            else:assert hashlib.sha256(data).hexdigest()==remaining.pop(m.name)
        assert not remaining
    keys=[archive,index,out/'judged-results.json',out/'verification.json',
        ROOT/'benchmarks/hybrid-candidate-judged-results-20261109.md',
        ROOT/'benchmarks/reviews/hybrid-v1-20261109T164821038655Z/human-judgments.json']
    sidecar.write_text(''.join(f'{sha(p)}  {p.relative_to(ROOT)}\n' for p in keys))
    print(json.dumps(dict(archive=str(archive.relative_to(ROOT)),sha256=sha(archive),files=len(files),bytes=archive.stat().st_size,
        all_member_checksums_verified=True),indent=2))


if __name__=='__main__':main()
