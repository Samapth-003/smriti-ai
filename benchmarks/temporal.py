"""Score interval lookup and conflict decisions independently of the memory retrieval benchmark."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from smriti import MemoryStore

DATA=Path(__file__).resolve().parents[1]/"datasets/temporal_test.json"
def run():
    fixture=json.loads(DATA.read_text(encoding="utf-8"))
    tp=fp=fn=correct=n=0
    with TemporaryDirectory() as tmp:
        store=MemoryStore(Path(tmp)/"facts.db")
        for event in fixture["events"]:
            store.create("bench",event["source"],source=event["source"],claim=event["claim"])
        for row in fixture["queries"]:
            actual=store.facts("bench",row["subject"],row["relation"],as_of=row["at"])
            values={c["value"] for c in actual["claims"]}
            correct+=values==set(row["values"])
            positive=len(set(row["values"]))>1
            predicted=actual["status"]=="unresolved"
            tp+=positive and predicted
            fp+=not positive and predicted
            fn+=positive and not predicted
            n+=1
    return {"queries":n,"correct_value_sets":correct,"accuracy":correct/n,"conflict_tp":tp,"conflict_fp":fp,
            "conflict_fn":fn,"conflict_f1":2*tp/(2*tp+fp+fn)}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
