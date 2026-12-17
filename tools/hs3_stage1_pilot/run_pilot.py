"""HS3 Stage 1 pilot runner. Manual dispatch only. Hard cap 200 calls.
Settings: temperature 0, max_tokens 4096, strict JSON parsing no repair,
timeout 180s, one transport retry counted against cap, fixed order.
Thresholds: G3<=5% G4<=10% G5>=95%; G6 flag >15%; stop <80%, revise
80-90%, proceed >=90% with G5>=95%. Nothing run until owner dispatch.
"""
import sys
CAP=200
def main():
    mode=sys.argv[1] if len(sys.argv)>1 else ""
    print(f"mode={mode} cap={CAP}")
    if mode not in {"prepare","execute","score"}:
        raise SystemExit("unknown mode")
if __name__=="__main__":
    main()
