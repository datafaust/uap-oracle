"""Package completed diagnostic evidence without PDFs/model weights or new inference."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[3]


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,required=True);args=parser.parse_args()
    out=args.run.resolve();comparison=json.loads((out/'comparison.json').read_text());review=ROOT/comparison['review_path']
    name=f'hybrid-v1-{out.name}';archive=ROOT/'benchmarks/artifacts'/f'{name}.tar.gz'
    sidecar=archive.with_name(name+'.sha256')
    assert not archive.exists() and not sidecar.exists(),'Never overwrite a completed archive'
    handoff=json.loads((review/'handoff.json').read_text())
    handoff.update(exact_narrative_duplicates=str((out/'preliminary-audit.json').relative_to(ROOT)),
        saved_artifact_verification=str((out/'saved-artifact-verification.json').relative_to(ROOT)),
        archive=str(archive.relative_to(ROOT)),checksums=str(sidecar.relative_to(ROOT)))
    save(review/'handoff.json',handoff)
    files={p for p in out.rglob('*') if p.is_file()}
    files|={p for p in review.rglob('*') if p.is_file()}
    for pattern in ('src/**/*.py','tests/*.py','config/*','migrations/*.sql','benchmarks/diagnostics/**/*.py','benchmarks/diagnostics/hybrid_v1/*.json','benchmarks/diagnostics/hybrid_v1/*.txt','benchmarks/*.json'):
        files|={p for p in ROOT.glob(pattern) if p.is_file()}
    old_review=ROOT/'benchmarks/reviews/fresh-v2-20261109T151845030197Z'
    files|={p for p in old_review.rglob('*') if p.is_file()}
    prior=ROOT/'benchmarks/results/fresh-v2-defaults-vs-reference/20261109T151845030197Z'
    files|={p for p in prior.rglob('*') if p.is_file()}
    for path in ('AGENTS.md','overview.md','README.md','benchmarks/README.md','pyproject.toml','uv.lock',
        'benchmarks/hybrid-candidate-design-20261109.md','benchmarks/hybrid-candidate-preliminary-20261109.md',
        'benchmarks/baseline-015-fresh-v2-defaults-vs-reference-20261109.md','benchmarks/fresh-v2-judged-review-20261109.md',
        'benchmarks/reranker-relevance-evaluation-design-20261108.md','docs/work-log/2026-11-09.md',
        'benchmarks/results/expanded-575-v3/20261108T181732492920Z/results.json',
        'benchmarks/results/expanded-575-v4-label-rescore/20261108T191316319418Z/results.json'):
        files.add(ROOT/path)
    files={p.resolve() for p in files}
    assert all(p.is_file() and p.is_relative_to(ROOT) for p in files)
    assert all(p.suffix.lower() not in ('.pdf','.onnx','.safetensors','.bin','.gz') and 'data/cache' not in str(p.relative_to(ROOT)) for p in files)
    index=review/'artifact-index.json'
    save(index,dict(run=str(out.relative_to(ROOT)),archive=str(archive.relative_to(ROOT)),
        external_sha256_manifest=str(sidecar.relative_to(ROOT)),
        description='Checksums of constituent artifacts; archive digest is in the external manifest to avoid circular self-hashing.',
        files={str(p.relative_to(ROOT)):sha(p) for p in sorted(files) if p!=index}))
    files.add(index)
    sums=''.join(f'{sha(p)}  {p.relative_to(ROOT)}\n' for p in sorted(files))
    with tarfile.open(archive,'x:gz') as tar:
        for path in sorted(files):tar.add(path,arcname=str(path.relative_to(ROOT)),recursive=False)
        data=sums.encode();info=tarfile.TarInfo('SHA256SUMS');info.size=len(data);tar.addfile(info,io.BytesIO(data))
    # Validate every member in the actual compressed archive, not just input files.
    with tarfile.open(archive) as tar:
        expected={str(p.relative_to(ROOT)):sha(p) for p in files}
        for member in tar.getmembers():
            assert member.isfile() and not member.name.startswith('/') and '..' not in Path(member.name).parts
            data=tar.extractfile(member).read()
            if member.name=='SHA256SUMS':assert data.decode()==sums
            else:assert hashlib.sha256(data).hexdigest()==expected.pop(member.name)
        assert not expected
    keys=[archive,index,review/'packet.json',review/'packet.md',review/'mapping-private.json',review/'reuse-links.json',review/'handoff.json',
        ROOT/'benchmarks/hybrid-candidate-design-20261109.md',ROOT/'benchmarks/hybrid-candidate-preliminary-20261109.md',
        ROOT/'benchmarks/diagnostics/hybrid_v1/config.json',out/'state-before.json',out/'state-after.json']
    sidecar.write_text(''.join(f'{sha(p)}  {p.relative_to(ROOT)}\n' for p in keys))
    print(json.dumps(dict(archive=str(archive),sha256=sha(archive),bytes=archive.stat().st_size,files=len(files),
        internal_checksum_verification=True,checksums=str(sidecar)),indent=2))


if __name__=='__main__':main()
