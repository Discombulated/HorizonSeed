#!/usr/bin/env python3
"""Independent offline verifier. Run from this directory in a full repository checkout."""
import ast, hashlib, json, math, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
M=json.loads((HERE/"manifest.json").read_text(encoding="utf-8"))
PIN=M["production_chunker"]["commit"]
def H(b): return hashlib.sha256(b).hexdigest()
def pinned():
    a=subprocess.check_output(["git","show",PIN+":app.py"],cwd=REPO,text=True)
    c=subprocess.check_output(["git","show",PIN+":contradiction_logic.py"],cwd=REPO,text=True)
    at,ct=ast.parse(a),ast.parse(c)
    def ass(tree,n): return next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id==n for t in x.targets))
    def fn(tree,n): return next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==n)
    an={"math":math}; exec(compile(ast.Module(body=[ass(at,n) for n in ("PASS2_MIN_CHUNK_CHARS","PASS2_MAX_CHUNK_CHARS","PASS2_OVERLAP")]+[fn(at,"compute_pass2_chunk_size")],type_ignores=[]),"<pinned-app>","exec"),an)
    cn={}; exec(compile(ast.Module(body=[ass(ct,"CHUNK_OVERLAP"),fn(ct,"chunk_text")],type_ignores=[]),"<pinned-logic>","exec"),cn)
    assert subprocess.check_output(["git","rev-parse",PIN+":app.py"],cwd=REPO,text=True).strip()==M["production_chunker"]["app_py_blob"]
    assert subprocess.check_output(["git","rev-parse",PIN+":contradiction_logic.py"],cwd=REPO,text=True).strip()==M["production_chunker"]["contradiction_logic_py_blob"]
    return an,cn
def spans(t,a,c):
    size=min(a["compute_pass2_chunk_size"](len(t),1),a["PASS2_MAX_CHUNK_CHARS"])
    chunks=list(c["chunk_text"](t,size,overlap=a["PASS2_OVERLAP"]))
    step=int(size*(1-a["PASS2_OVERLAP"]))
    out=[(i*step,min(len(t),i*step+size)) for i in range(len(chunks))]
    assert all(ch==t[x:y] for ch,(x,y) in zip(chunks,out))
    return out
def overlaps(w,s,e): return [i for i,(a,b) in enumerate(w) if max(a,s)<min(b,e)]
def full(w,s,e): return [i for i,(a,b) in enumerate(w) if a<=s and e<=b]
def line(t,p):
    s=t.rfind("\n",0,max(0,p))+1; e=t.find("\n",p)
    return (len(t) if e<0 else e)-s
def med(t,sp):
    v=sorted(len(x) for x in t[sp[0]:sp[1]].split("\n") if x)
    if not v:return 0
    k=len(v)//2
    return v[k] if len(v)%2 else (v[k-1]+v[k])/2
def main():
    source_path=REPO/"docs/experiments/fixtures/run27-canonical-legacy-poppler.txt"
    registry=REPO/"docs/experiments/run27-v26-sampling-registry-v1.json"
    plants=REPO/"docs/experiments/run27-v2-plant-registry-v1.json"
    raw=source_path.read_bytes(); source=raw.decode("utf-8")
    assert H(raw)==M["inputs"]["canonical"]["sha256"]
    assert H(registry.read_bytes())==M["inputs"]["sampling_registry"]["sha256"]
    assert H(plants.read_bytes())==M["inputs"]["plant_registry"]["sha256"]
    a,c=pinned(); entries=M["documents"]
    assert len(entries)==54 and len({e["sha256"] for e in entries})==54
    counts={"plant":0,"control":0,"baseline":0}
    for e in entries:
        b=(HERE/"documents"/e["filename"]).read_bytes(); t=b.decode("utf-8")
        assert H(b)==e["sha256"] and len(t)==e["characters"] and len(b)==e["utf8_bytes"]
        counts[e["kind"]]+=1
        if e["kind"]=="baseline": assert b==raw; continue
        off,ins=e["raw_offset"],e["insertion"]
        assert t==source[:off]+ins+source[off:] and t[:off]+t[off+len(ins):]==source
        assert t[e["insertion_span"][0]:e["insertion_span"][1]]==ins
        w=spans(t,a,c); assert [list(x) for x in w]==e["chunk_windows"] and len(t)<=63140
        if e["kind"]=="plant":
            assert ins==" "+e["sentence"] and "\n" not in ins and t.count(e["sentence"])==1
            assert H(b)==e["post_insertion_document_sha256"]
            assert overlaps(w,*e["sentence_span"])==e["plant_chunk_ids"]
            for p in e["partners"]:
                assert source[p["source_span"][0]:p["source_span"][1]]==t[p["modified_span"][0]:p["modified_span"][1]]
                assert overlaps(w,*p["modified_span"])==p["chunk_ids"]
        else:
            assert H(b)==e["post_insertion_document_sha256"]
            if e["control_id"] in ("C2","C3"): assert ins==" "+e["sentence"] and "\n" not in ins
            ci,pi=full(w,*e["sentence_span"]),full(w,*e["partner_span"])
            assert ci==e["control_fully_contained_chunk_ids"] and pi==e["partner_fully_contained_chunk_ids"]
            assert sorted(set(ci)&set(pi))==e["shared_window_ids"]
            assert source[e["partner_source_span"][0]:e["partner_source_span"][1]]==t[e["partner_span"][0]:e["partner_span"][1]]
            if e["control_id"]=="C3":
                assert "\n" not in ins
                assert t[e["paragraph_scope"][1]+len(ins):]==source[e["paragraph_scope"][1]:]
        pos=off+(2 if e["kind"]=="control" and e["control_id"]=="C1" else 0)
        assert line(t,pos)==e["line_length_containing_insertion"]
        assert line(source,off)==e["original_line_length"]
        assert med(source,e["paragraph_scope"])==e["paragraph_median_line_length"]
    assert counts=={"plant":50,"control":3,"baseline":1}
    assert max(e["characters"] for e in entries)==63139
    print(json.dumps({"status":"PASS","counts":counts,"unique_hashes":54,"max_characters":63139},sort_keys=True))
if __name__=="__main__": main()
