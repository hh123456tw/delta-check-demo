"""模擬貼錯標籤：把這一次的結果換成另一位病人的，看燈號抓到幾個。"""
import random

from delta import HOURS, light, load, pairs


def comparable():
    return [r for r in pairs(load()[0]) if r["prev"] is not None and r["hours"] <= HOURS]


def swapped(ready, seed, n=100):
    """回傳 n 組（上一次, 別人的這一次）。"""
    rng = random.Random(seed)
    return [(r["prev"], rng.choice([x for x in ready if x["patient"] != r["patient"]])["value"])
            for r in rng.sample(ready, n)]


def trial(ready, seed):
    lights = [light(prev, now) for prev, now in swapped(ready, seed)]
    return {c: lights.count(c) for c in "紅黃綠"}


if __name__ == "__main__":
    ready = comparable()
    print("100 次貼錯標籤：", trial(ready, 1))
    many = [trial(ready, s) for s in range(300)]
    for c in "紅黃綠":
        v = sorted(t[c] for t in many)
        print(f"{c} 重複 300 次：平均 {sum(v) / len(v):.1f}，中間 95% 在 {v[7]}～{v[292]}")
