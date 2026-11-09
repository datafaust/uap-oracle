"""One frozen diagnostic candidate generator; never imported by the application."""
import math
import re
from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

from uap_oracle import api
from uap_oracle.query_policy import formulations
from uap_oracle.text_views import spacing_view
from uap_oracle.token_budget import untruncated

TOKEN = re.compile(r'[a-z0-9]+')


def tokens(text):
    return TOKEN.findall(text.lower())


class Lexical:
    def __init__(self, items, config):
        self.items = items
        self.config = config
        self.counts = [Counter(tokens(spacing_view(x['passage'])[0])) for x in items]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average = sum(self.lengths) / len(items)
        self.df = Counter(t for c in self.counts for t in c)

    def retrieve(self, query):
        terms = sorted(set(tokens(query)))
        cfg = self.config
        scored = []
        for item, counts, length in zip(self.items, self.counts, self.lengths, strict=True):
            score = 0.0
            for term in terms:
                tf = counts[term]
                if tf:
                    idf = math.log(1 + (len(self.items) - self.df[term] + .5) / (self.df[term] + .5))
                    score += idf * tf * (cfg['k1'] + 1) / (tf + cfg['k1'] * (1 - cfg['b'] + cfg['b'] * length / self.average))
            if score > 0:
                scored.append({**item, 'score': score})
        scored.sort(key=lambda x: (-x['score'], x['chunk_id']))
        docs = {}
        for item in scored:
            docs.setdefault(item['document_id'], item)
        return sorted(docs.values(), key=lambda x: (-x['score'], x['source']['original_filename'], x['document_id']))[:cfg['depth']]


def fuse(vector, lexical, config):
    """RRF unique documents, with explicitly frozen vector-parent preference."""
    branches = [{x['document_id']: (i, x) for i, x in enumerate(xs, 1)} for xs in (vector, lexical)]
    rows = []
    for did in set(branches[0]) | set(branches[1]):
        v, l = (b.get(did) for b in branches)
        parent = (v or l)[1]
        score = sum(w / (config['k'] + entry[0]) for w, entry in zip(config['weights'], (v, l), strict=True) if entry)
        rows.append({**parent, 'candidate_fusion': dict(score=score,
            vector_rank=v[0] if v else None, lexical_rank=l[0] if l else None,
            vector_score=v[1]['score'] if v else None, lexical_score=l[1]['score'] if l else None,
            vector_chunk_id=v[1]['chunk_id'] if v else None, lexical_chunk_id=l[1]['chunk_id'] if l else None,
            parent_branch='vector' if v else 'lexical')})
    rows.sort(key=lambda x: (-x['candidate_fusion']['score'], x['source']['original_filename'], x['document_id']))
    return rows[:config['cutoff']], rows


def search(query, arm, lexical, config, trace=None):
    """Reuse the real API. Scoped callback patching is single-thread diagnostic only."""
    retrieve = api.retrieve_spacing
    scorer = api._score
    queries = iter(formulations(query, config['reference']['query_policy']))

    def candidate_callback(conn, vector, version, collection_id, retrieval, limit):
        formulation = next(queries)
        if arm == 'control':
            result = retrieve(conn, vector, version, collection_id, retrieval, limit)
            if trace is not None:
                trace['retrievals'].append(dict(query=formulation, vector=result, lexical=[], fusion=[], pool=result))
            return result
        assert arm == 'experimental' and limit == config['fusion']['cutoff']
        vector_rows = retrieve(conn, vector, version, collection_id, retrieval, config['vector']['depth'])
        lexical_rows = lexical.retrieve(formulation)
        result, fused = fuse(vector_rows, lexical_rows, config['fusion'])
        if trace is not None:
            trace['retrievals'].append(dict(query=formulation, vector=vector_rows, lexical=lexical_rows, fusion=fused, pool=result))
        return result

    def score_callback(query, candidates, limit):
        output = scorer(query, candidates, limit)
        trace['reranker_inputs'].append(dict(query=query, candidates=deepcopy(candidates),
            prepared_passages=[x.get('derived_search_text', x['passage']) for x in candidates],
            output=deepcopy(output)))
        return output

    def capture(original, tokenizer, name):
        full_tokenizer = untruncated(tokenizer)
        def tokenize(inputs, **kwargs):
            actual = original(inputs, **kwargs)
            expected = full_tokenizer.encode_batch(inputs)
            for runtime, full in zip(actual, expected, strict=True):
                ids = [i for i, mask in zip(runtime.ids, runtime.attention_mask, strict=True) if mask]
                assert ids == full.ids, 'runtime token IDs differ from untruncated inputs'
                assert len(ids) <= 512
            trace['runtime_tokens'].append(dict(model=name, inputs=inputs, token_ids=[x.ids for x in expected]))
            return actual
        return tokenize

    with ExitStack() as stack:
        # Control timing calls the unmodified API without a callback wrapper.
        if arm != 'control' or trace is not None:
            stack.enter_context(patch.object(api, 'retrieve_spacing', candidate_callback))
        if trace is not None:
            from uap_oracle.embeddings import model
            from uap_oracle.rerank import rerank_model
            trace.update(retrievals=[], reranker_inputs=[], runtime_tokens=[])
            stack.enter_context(patch.object(api, '_score', score_callback))
            for name, m in [('embedding', model().model), ('reranker', rerank_model().model)]:
                stack.enter_context(patch.object(m, 'tokenize', capture(m.tokenize, m.tokenizer, name)))
        return api.search(q=query, **config['shared'], **config['reference'])
