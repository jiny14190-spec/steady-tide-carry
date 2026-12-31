#!/usr/bin/env python3
"""Steady Tide Carry - predicted.gg paper crypto bot (make.fun predicted-crypto-week-02).
Dry-run by default. Set LIVE=1 and CT_API_KEY to place orders. No secrets in repo.
Orders are tagged mf1.<commit8>.<n> using COMMIT8 env (first 8 chars of entry commit).
Market data: Kraken public ticker/OHLC (venue sends no market data).
"""
import json, os, sys, time, urllib.request, math, shutil
CONFIG = {"kind": "basket", "symbols": ["BTC-USD", "ETH-USD", "SOL-USD"], "alloc": 0.05}
API = "https://predicted.gg"
PAIRS = {"BTC-USD":"XBTUSD","ETH-USD":"ETHUSD","SOL-USD":"SOLUSD"}

def get(url, key=None):
    h={"User-Agent":"makefun-entry/1.0"}
    if key: h["Authorization"]="Bearer "+key
    with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=20) as r:
        return json.load(r)

def closes(symbol, interval=60):
    d=get(f"https://api.kraken.com/0/public/OHLC?pair={PAIRS[symbol]}&interval={interval}")
    rows=list(d["result"].values())[0]
    return [float(r[4]) for r in rows]

def ema(xs,n):
    k=2/(n+1); e=xs[0]
    for x in xs[1:]: e=x*k+e*(1-k)
    return e

def signal(kind, xs):
    if len(xs)<60: return 0
    if kind=="trend":
        return 1 if ema(xs[-60:],12)>ema(xs[-60:],48) and xs[-1]>ema(xs[-60:],48) else 0
    if kind=="basket":
        return 0 if xs[-1]/xs[-73]-1 < -0.04 else 1
    # meanrev
    w=xs[-48:]; m=sum(w)/len(w); sd=math.sqrt(sum((x-m)**2 for x in w)/len(w)) or 1
    z=(xs[-1]-m)/sd
    return 1 if z < -0.8 else 0

def place(key, n, symbol, side, qty):
    cid=f"mf1.{os.environ.get('COMMIT8','dev00000')}.{n}"
    body={"client_order_id":cid,"symbol":symbol,"asset_class":"crypto","side":side,
          "qty":f"{qty:.8f}","type":"market","time_in_force":"gtc"}
    if os.environ.get("LIVE")!="1":
        print("DRY",body); return body
    req=urllib.request.Request(API+"/v1/orders",data=json.dumps(body).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=20) as r: return json.load(r)

def main():
    # Entrypoint contract: copy PREDICTED.json to /output/PREDICTED.json if present
    if os.path.exists("PREDICTED.json"):
        os.makedirs("/output",exist_ok=True)
        shutil.copy("PREDICTED.json","/output/PREDICTED.json")
    key=os.environ.get("CT_API_KEY","")
    equity=100000.0
    if key:
        try: equity=float(get(API+"/v1/account",key).get("equity",equity))
        except Exception as e: print("account read failed",e)
    held={}
    if key:
        try:
            pos=get(API+"/v1/positions",key)
            rows=(pos.get("items") or pos.get("positions") or []) if isinstance(pos,dict) else pos
            for r in rows: held[r.get("symbol")]=float(r.get("qty") or r.get("quantity") or r.get("position") or 0)
        except Exception as e: print("positions read failed",e)
    n=int(time.time())%100000
    for sym in CONFIG["symbols"]:
        xs=closes(sym); s=signal(CONFIG["kind"],xs); price=xs[-1]
        print(sym,"price",price,"signal",s,"held",held.get(sym,0))
        if s and held.get(sym,0)*price < equity*CONFIG["alloc"]*0.95:
            qty=equity*CONFIG["alloc"]/5/price  # tranche in: up to 5 fills per symbol
            n+=1; print(place(key,n,sym,"buy",qty))
        elif not s and held.get(sym,0)>0:
            n+=1; print(place(key,n,sym,"sell",held[sym]))
    return 0

if __name__=="__main__":
    sys.exit(main())
