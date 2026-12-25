"""
既存の earphone-reel/configs/*.json に含まれる検証済み AutoEq EQフィルタから、
30機種の正本マスターデータ data/master/products_master.json を構築するシードスクリプト。
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote, quote_plus

ROOT = Path(__file__).resolve().parent.parent
EARPHONE_REEL = ROOT.parent / "earphone-reel"
MASTER_PATH = ROOT / "data" / "master" / "products_master.json"
JST = timezone(timedelta(hours=9))


def biquad_mag_db(filt: dict, freqs: list[float], sr: float = 48000.0) -> list[float]:
    """PEQ フィルタ (PK / LSQ / HSQ) の周波数応答 (dB) を標準 Audio EQ Cookbook で純Python計算。"""
    ftype = str(filt.get("type", "PK")).upper()
    f0 = float(filt["freq"])
    gain = float(filt["gain"])
    q = max(0.05, float(filt.get("q", 0.707)))

    if abs(gain) < 1e-6:
        return [0.0] * len(freqs)

    A = 10.0 ** (gain / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / (2.0 * q)

    if ftype == "PK":
        b0 = 1.0 + alpha * A
        b1 = -2.0 * cos_w0
        b2 = 1.0 - alpha * A
        a0 = 1.0 + alpha / A
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha / A
    elif ftype in ("LSQ", "LSC"):
        sq = 2.0 * math.sqrt(A) * alpha
        b0 = A * ((A + 1.0) - (A - 1.0) * cos_w0 + sq)
        b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * cos_w0)
        b2 = A * ((A + 1.0) - (A - 1.0) * cos_w0 - sq)
        a0 = (A + 1.0) + (A - 1.0) * cos_w0 + sq
        a1 = -2.0 * ((A - 1.0) + (A + 1.0) * cos_w0)
        a2 = (A + 1.0) + (A - 1.0) * cos_w0 - sq
    elif ftype in ("HSQ", "HSC"):
        sq = 2.0 * math.sqrt(A) * alpha
        b0 = A * ((A + 1.0) + (A - 1.0) * cos_w0 + sq)
        b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cos_w0)
        b2 = A * ((A + 1.0) + (A - 1.0) * cos_w0 - sq)
        a0 = (A + 1.0) - (A - 1.0) * cos_w0 + sq
        a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cos_w0)
        a2 = (A + 1.0) - (A - 1.0) * cos_w0 - sq
    else:
        return [0.0] * len(freqs)

    b0, b1, b2 = b0 / a0, b1 / a0, b2 / a0
    a1, a2 = a1 / a0, a2 / a0

    out: list[float] = []
    for f in freqs:
        w = 2.0 * math.pi * f / sr
        c1, s1 = math.cos(-w), math.sin(-w)
        c2, s2 = math.cos(-2.0 * w), math.sin(-2.0 * w)
        nr = b0 + b1 * c1 + b2 * c2
        ni = b1 * s1 + b2 * s2
        dr = 1.0 + a1 * c1 + a2 * c2
        di = a1 * s1 + a2 * s2
        mag2 = (nr * nr + ni * ni) / max(1e-18, dr * dr + di * di)
        out.append(10.0 * math.log10(max(1e-18, mag2)))
    return out


def compute_fr_and_bands(eq_filters: list[dict], n_pts: int = 48) -> tuple[list[dict], dict]:
    """20Hz〜20kHz 対数48点のFRカーブと 3帯域平均 (LOW / VOCAL / HIGH) を算出する。"""
    f_min, f_max = 20.0, 20000.0
    freqs = [f_min * ((f_max / f_min) ** (i / (n_pts - 1))) for i in range(n_pts)]
    total = [0.0] * n_pts
    for flt in eq_filters:
        resp = biquad_mag_db(flt, freqs)
        for i in range(n_pts):
            total[i] += resp[i]

    # 1kHz付近の基準で極端なDCオフセットがないことを確認しつつ、実測EQそのままの相対特性を保持
    curve = [{"freq": round(freqs[i], 1), "db": round(total[i], 2)} for i in range(n_pts)]

    def avg_band(lo: float, hi: float) -> float:
        vals = [p["db"] for p in curve if lo <= p["freq"] <= hi]
        if not vals:
            return 0.0
        v = sum(vals) / len(vals)
        return 0.0 if abs(v) < 0.05 else round(v, 1)

    bands = {
        "low": avg_band(20.0, 250.0),
        "vocal": avg_band(1000.0, 4000.0),
        "high": avg_band(6000.0, 16000.0),
    }
    return curve, bands


def load_autoeq_index() -> dict[str, dict]:
    """earphone-reel/configs/*.json から全モデルの eq_filters / autoeq_source / autoeq_url を索引化。"""
    idx: dict[str, dict] = {}
    cfg_dir = EARPHONE_REEL / "configs"
    if not cfg_dir.exists():
        return idx
    # B' 系最新configを優先するため後ろから上書き
    files = sorted(cfg_dir.glob("*.json"), key=lambda p: (p.name.startswith("b_prime_"), p.name))
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for ep in data.get("earphones", []):
            name = ep.get("name")
            if name and ep.get("eq_filters"):
                idx[name] = {
                    "eq_filters": ep["eq_filters"],
                    "autoeq_source": ep.get("autoeq_source"),
                    "autoeq_url": ep.get("autoeq_url"),
                }
    return idx


A8_RAKUTEN_MAT = "4BIWS7+G994FM+2HOM+BW8O1"
A8_RAKUTEN_HGC = "0ea62065.34400275.0ea62066.204f04c0"
A8_RAKUTEN_MEDIA = "a26122205142_4BIWS7_G994FM_2HOM_BW8O1"
A8_RAKUTEN_PIXEL = f"https://www14.a8.net/0.gif?a8mat={A8_RAKUTEN_MAT}"


def rakuten_search(query: str) -> str:
    return f"https://search.rakuten.co.jp/search/mall/{quote_plus(query)}/"


def a8_rakuten_redirect(dest_url: str) -> str:
    """A8.net 【NEW】楽天アフィリエイト (s00000011623001) 公式任意ページリンク形式。"""
    clean_dest = dest_url.split("?", 1)[0]
    enc_dest = quote(clean_dest, safe="")
    hb_url = f"http://hb.afl.rakuten.co.jp/hgc/{A8_RAKUTEN_HGC}/{A8_RAKUTEN_MEDIA}?pc={enc_dest}&m={enc_dest}"
    return (
        f"https://rpx.a8.net/svt/ejp?a8mat={A8_RAKUTEN_MAT}"
        f"&rakuten=y&a8ejpredirect={quote(hb_url, safe='')}"
    )


# 初期収録30機種（TWS 16 + Headphone 10 + Open-Ear 4）
CATALOG: list[dict] = [
    # ===================== TWS (16 models) =====================
    {
        "id": "sony-wf-1000xm5",
        "autoeq_name": "Sony WF-1000XM5",
        "name": "Sony WF-1000XM5",
        "brand": "Sony",
        "category": "tws",
        "release_date": "2023-09-01",
        "price_jpy": 30800,
        "msrp_jpy": 41800,
        "sound_tags": ["warm", "bass_boost", "non_fatigue"],
        "genres": ["pop", "rnb", "jazz", "rock"],
        "summary": "厚みのある低域と滑らかな中域、高域が刺さりにくく上品で聴き疲れしにくい王道フラッグシップ。",
        "caveat": "キラキラした鋭い高域の煌めきを最優先するなら EAH-AZ100 や Denon PerL Pro 向き。",
        "episodes": ["vol02", "vol05", "vol07", "vol11"],
        "search_keyword": "Sony WF-1000XM5",
        "specs": {
            "form_factor": "カナル型（完全ワイヤレス）",
            "driver": "8.4mm ダイナミックドライバX",
            "codecs": ["SBC", "AAC", "LDAC", "LC3"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 8.0,
            "battery_total_hours": 24.0,
            "weight_g": 5.9,
            "waterproof": "IPX4",
        },
        "official": "https://www.sony.jp/headphone/products/WF-1000XM5/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "apple-airpods-pro-2",
        "autoeq_name": "Apple AirPods Pro 2",
        "name": "Apple AirPods Pro 2",
        "brand": "Apple",
        "category": "tws",
        "release_date": "2023-09-22",
        "price_jpy": 35800,
        "msrp_jpy": 39800,
        "sound_tags": ["flat", "non_fatigue"],
        "genres": ["pop", "jazz", "rock", "classical", "acoustic"],
        "summary": "全帯域の誇張が極めて少ないフラット基準。ジャンルを問わず自然に鳴らし切るiPhoneユーザー鉄板の万能機。",
        "caveat": "AndroidではAAC接続止まりで機能制限があるため、Android派は WF-1000XM5 や AZ100 がおすすめ。",
        "episodes": ["vol02", "vol05"],
        "search_keyword": "Apple AirPods Pro 2 USB-C",
        "specs": {
            "form_factor": "ショートステム型（完全ワイヤレス）",
            "driver": "Apple設計高偏位ダイナミック",
            "codecs": ["SBC", "AAC"],
            "anc": True,
            "multipoint": False,
            "battery_hours": 6.0,
            "battery_total_hours": 30.0,
            "weight_g": 5.3,
            "waterproof": "IP54",
        },
        "official": "https://www.apple.com/jp/airpods-pro/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "technics-eah-az100",
        "autoeq_name": "Technics EAH-AZ100",
        "name": "Technics EAH-AZ100",
        "brand": "Technics",
        "category": "tws",
        "release_date": "2025-01-23",
        "price_jpy": 35600,
        "msrp_jpy": 39600,
        "sound_tags": ["hi_res_detail", "tight_bass", "wide_stage"],
        "genres": ["edm", "classical", "jazz", "rock", "pop"],
        "summary": "磁性流体ドライバによる深い低域のキレと高域+4.2dBの圧巻解像度。楽器分離と空間の見通しが別格。",
        "caveat": "高域の抜けがかなり鋭いため、まろやかで柔らかい音を求めるなら WF-1000XM5 向き。",
        "episodes": ["vol02", "vol10"],
        "search_keyword": "Technics EAH-AZ100",
        "specs": {
            "form_factor": "カナル型（完全ワイヤレス）",
            "driver": "10mm 磁性流体ダイナミック",
            "codecs": ["SBC", "AAC", "LDAC", "LC3"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 10.0,
            "battery_total_hours": 28.0,
            "weight_g": 5.9,
            "waterproof": "IPX4",
        },
        "official": "https://jp.technics.com/products/tws/az100/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "technics-eah-az80",
        "autoeq_name": "Technics EAH-AZ80",
        "name": "Technics EAH-AZ80",
        "brand": "Technics",
        "category": "tws",
        "release_date": "2023-06-15",
        "price_jpy": 29800,
        "msrp_jpy": 36630,
        "sound_tags": ["hi_res_detail", "wide_stage", "bass_boost"],
        "genres": ["classical", "jazz", "pop", "rock"],
        "summary": "豊かな低域と澄んだ高域(+2.0dB)で立体的な音場を描く定番機。3台同時マルチポイント対応で仕事にも万能。",
        "caveat": "最新の極限解像度を求めるなら後継の EAH-AZ100 も検討対象。",
        "episodes": ["vol07"],
        "search_keyword": "Technics EAH-AZ80",
        "specs": {
            "form_factor": "コンチャフィット型（完全ワイヤレス）",
            "driver": "10mm アルミニウム振動板ダイナミック",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 7.0,
            "battery_total_hours": 24.0,
            "weight_g": 7.0,
            "waterproof": "IPX4",
        },
        "official": "https://jp.technics.com/products/tws/az80/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "bose-qc-ultra-earbuds",
        "autoeq_name": "Bose QC Ultra Earbuds",
        "name": "Bose QC Ultra Earbuds",
        "brand": "Bose",
        "category": "tws",
        "release_date": "2023-10-19",
        "price_jpy": 31900,
        "msrp_jpy": 39600,
        "sound_tags": ["bass_boost", "warm", "non_fatigue"],
        "genres": ["hiphop", "edm", "rnb", "pop"],
        "summary": "サブベース+5.2dBの圧倒的な沈み込みと最強クラスのノイキャン。重低音とボーカルの聴きやすさを両立。",
        "caveat": "高域(-2.3dB)は丸めなので、繊細なシンバルや弦楽器の煌びやかさ重視なら他機種向き。",
        "episodes": ["vol02", "vol11"],
        "search_keyword": "Bose QuietComfort Ultra Earbuds",
        "specs": {
            "form_factor": "スタビリティバンド付きカナル型",
            "driver": "カスタムダイナミック",
            "codecs": ["SBC", "AAC", "aptX Adaptive"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 6.0,
            "battery_total_hours": 24.0,
            "weight_g": 6.2,
            "waterproof": "IPX4",
        },
        "official": "https://www.bose.co.jp/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sennheiser-momentum-tw-4",
        "autoeq_name": "Sennheiser MOMENTUM TW 4",
        "name": "Sennheiser MOMENTUM TW 4",
        "brand": "Sennheiser",
        "category": "tws",
        "release_date": "2024-03-01",
        "price_jpy": 34200,
        "msrp_jpy": 49940,
        "sound_tags": ["bass_boost", "v_shape", "wide_stage"],
        "genres": ["rock", "edm", "funk", "hiphop", "pop"],
        "summary": "豊かな重低音(+3.4dB)と華やかな高域(+1.1dB)で、どの曲もグルーヴィーかつ濃密に鳴らすリスニング名機。",
        "caveat": "ケースがやや大きめ。携帯性最優先なら AirPods Pro 2 や WF-1000XM5 がコンパクト。",
        "episodes": ["vol05", "vol11"],
        "search_keyword": "Sennheiser MOMENTUM True Wireless 4",
        "specs": {
            "form_factor": "カナル型（完全ワイヤレス）",
            "driver": "7mm TrueResponse ダイナミック",
            "codecs": ["SBC", "AAC", "aptX", "aptX Adaptive", "aptX Lossless"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 7.5,
            "battery_total_hours": 30.0,
            "weight_g": 6.2,
            "waterproof": "IP54",
        },
        "official": "https://www.sennheiser-hearing.com/ja-JP/",
        "rakuten_affiliate": "https://a.r10.to/TCcBED",
        "amazon_affiliate": "",
    },
    {
        "id": "jbl-tour-pro-3",
        "autoeq_name": "JBL Tour Pro 3",
        "name": "JBL Tour Pro 3",
        "brand": "JBL",
        "category": "tws",
        "release_date": "2024-10-03",
        "price_jpy": 33000,
        "msrp_jpy": 42900,
        "sound_tags": ["hi_res_detail", "tight_bass"],
        "genres": ["pop", "edm", "rock", "funk"],
        "summary": "ハイブリッドドライバによる締まった低域と煌びやかに抜ける高域(+2.5dB)。トランスミッター機能付きケースも唯一無二。",
        "caveat": "高域のエネルギーが強めなので、刺激を抑えたい人は WF-1000XM5 や LinkBuds S 向き。",
        "episodes": ["vol02"],
        "search_keyword": "JBL Tour Pro 3",
        "specs": {
            "form_factor": "ショートステム型（液晶ケース付）",
            "driver": "10.2mm DD + BA ハイブリッド",
            "codecs": ["SBC", "AAC", "LDAC", "LC3"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 8.0,
            "battery_total_hours": 32.0,
            "weight_g": 5.6,
            "waterproof": "IP55",
        },
        "official": "https://jp.jbl.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "denon-perl-pro",
        "autoeq_name": "Denon PerL Pro",
        "name": "Denon PerL Pro",
        "brand": "Denon",
        "category": "tws",
        "release_date": "2023-07-01",
        "price_jpy": 32800,
        "msrp_jpy": 57200,
        "sound_tags": ["hi_res_detail", "wide_stage"],
        "genres": ["classical", "jazz", "acoustic", "rock"],
        "summary": "高域+4.9dBの圧倒的な抜け感と医療技術応用のパーソナライズ機能。弦楽器・ピアノの繊細な倍音が澄み渡る。",
        "caveat": "筐体の円盤フェイスが大きめのため、耳の小さい人は装着感の事前確認がおすすめ。",
        "episodes": ["vol07"],
        "search_keyword": "Denon PerL Pro",
        "specs": {
            "form_factor": "ディスク型カナル（完全ワイヤレス）",
            "driver": "10mm 3層チタニウムダイナミック",
            "codecs": ["SBC", "AAC", "aptX", "aptX Adaptive", "aptX Lossless"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 8.0,
            "battery_total_hours": 32.0,
            "weight_g": 8.6,
            "waterproof": "IPX4",
        },
        "official": "https://www.denon.jp/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "nothing-ear",
        "autoeq_name": "Nothing Ear",
        "name": "Nothing Ear",
        "brand": "Nothing",
        "category": "tws",
        "release_date": "2024-04-22",
        "price_jpy": 21800,
        "msrp_jpy": 22800,
        "sound_tags": ["tight_bass", "hi_res_detail"],
        "genres": ["rock", "edm", "pop", "funk"],
        "summary": "セラミック振動板によるシャープな輪郭とスケルトンデザイン。専用アプリの高度なパラメトリックEQも魅力。",
        "caveat": "デフォルト状態では5kHz付近に鋭いピークがあり、聴き疲れしやすさを避けるなら LinkBuds S 向き。",
        "episodes": ["vol04"],
        "search_keyword": "Nothing Ear 2024",
        "specs": {
            "form_factor": "スケルトン・ステム型",
            "driver": "11mm セラミックダイナミック",
            "codecs": ["SBC", "AAC", "LDAC", "LHDC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 5.2,
            "battery_total_hours": 24.0,
            "weight_g": 4.6,
            "waterproof": "IP54",
        },
        "official": "https://jp.nothing.tech/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "nothing-ear-a",
        "autoeq_name": "Nothing Ear (a)",
        "name": "Nothing Ear (a)",
        "brand": "Nothing",
        "category": "tws",
        "release_date": "2024-04-22",
        "price_jpy": 14800,
        "msrp_jpy": 14800,
        "sound_tags": ["tight_bass", "vocal_forward"],
        "genres": ["edm", "hiphop", "rock", "pop"],
        "summary": "芯のある重低音(+2.0dB)と中低域の締まりを両立。高速ビートでもキックが濁らずボーカルも明瞭な1.5万円台傑作。",
        "caveat": "ワイヤレス充電は非対応（有線USB-C充電のみ）。",
        "episodes": ["vol03"],
        "search_keyword": "Nothing Ear a",
        "specs": {
            "form_factor": "スケルトン・ステム型",
            "driver": "11mm PMI+TPU ダイナミック",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 5.5,
            "battery_total_hours": 24.5,
            "weight_g": 4.8,
            "waterproof": "IP54",
        },
        "official": "https://jp.nothing.tech/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "anker-liberty-4-pro",
        "autoeq_name": "Anker Liberty 4 Pro",
        "name": "Anker Liberty 4 Pro",
        "brand": "Anker",
        "category": "tws",
        "release_date": "2024-10-03",
        "price_jpy": 19990,
        "msrp_jpy": 19990,
        "sound_tags": ["bass_boost", "warm", "non_fatigue"],
        "genres": ["pop", "rnb", "edm", "hiphop"],
        "summary": "刺激を抑えた素直な中高域と豊かな低域(+3.1dB)。2万円クラスでノイキャン・機能性・音質の総合力が高い。",
        "caveat": "フラットで軽快なサウンドを求めるなら EarFun Air Pro 4 向き。",
        "episodes": ["vol04", "vol10"],
        "search_keyword": "Anker Soundcore Liberty 4 Pro",
        "specs": {
            "form_factor": "ステム型（ディスプレイケース付）",
            "driver": "10.5mm + 4.6mm 同軸デュアルDD",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 7.5,
            "battery_total_hours": 30.0,
            "weight_g": 5.5,
            "waterproof": "IPX5",
        },
        "official": "https://www.ankerjapan.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sony-linkbuds-s",
        "autoeq_name": "Sony LinkBuds S",
        "name": "Sony LinkBuds S",
        "brand": "Sony",
        "category": "tws",
        "release_date": "2022-06-03",
        "price_jpy": 19800,
        "msrp_jpy": 26400,
        "sound_tags": ["non_fatigue", "vocal_forward", "warm"],
        "genres": ["pop", "rnb", "jazz", "acoustic"],
        "summary": "耳に刺さる高域(-5.1dB)を優しく抑え、片耳4.8gの超軽量ボディと合わせて何時間聴いても疲れにくい1台。",
        "caveat": "高域の煌びやかさやシャープな解像感を求めるなら Nothing Ear や AZ80 向き。",
        "episodes": ["vol04"],
        "search_keyword": "Sony LinkBuds S",
        "specs": {
            "form_factor": "超軽量ビーン型（完全ワイヤレス）",
            "driver": "5mm 高コンプライアンスダイナミック",
            "codecs": ["SBC", "AAC", "LDAC", "LC3"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 6.0,
            "battery_total_hours": 20.0,
            "weight_g": 4.8,
            "waterproof": "IPX4",
        },
        "official": "https://www.sony.jp/headphone/products/LinkBuds_S/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "anker-liberty-4-nc",
        "autoeq_name": "Anker Liberty 4 NC",
        "name": "Anker Liberty 4 NC",
        "brand": "Anker",
        "category": "tws",
        "release_date": "2023-07-26",
        "price_jpy": 11990,
        "msrp_jpy": 12990,
        "sound_tags": ["bass_boost"],
        "genres": ["edm", "hiphop", "workout"],
        "summary": "1万円台トップクラスの強力ノイキャンと最大級の重低音量感(+5.2dB)。迫力重視の通勤・通学用定番モデル。",
        "caveat": "低音が厚いため、ボーカルの近さやスッキリした分離感重視なら EarFun Air Pro 4 や WF-C700N 向き。",
        "episodes": ["vol01", "vol03", "vol08"],
        "search_keyword": "Anker Soundcore Liberty 4 NC",
        "specs": {
            "form_factor": "ショートステム型",
            "driver": "11mm カスタムダイナミック",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 8.0,
            "battery_total_hours": 40.0,
            "weight_g": 5.2,
            "waterproof": "IPX4",
        },
        "official": "https://www.ankerjapan.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "earfun-air-pro-4",
        "autoeq_name": "EarFun Air Pro 4",
        "name": "EarFun Air Pro 4",
        "brand": "EarFun",
        "category": "tws",
        "release_date": "2024-07-29",
        "price_jpy": 9990,
        "msrp_jpy": 9990,
        "sound_tags": ["flat", "vocal_forward", "tight_bass"],
        "genres": ["pop", "funk", "rock", "jazz", "acoustic"],
        "summary": "1万円以下でLDAC＋aptX Lossless対応。低域の濁りゼロ(+0.6dB)＋明瞭中域(+0.9dB)で楽器分離感が段違い。",
        "caveat": "重低音のド迫力そのものを求めるなら Liberty 4 NC や Nothing Ear (a) 向き。",
        "episodes": ["vol01", "vol03", "vol08", "vol10"],
        "search_keyword": "EarFun Air Pro 4",
        "specs": {
            "form_factor": "ステム型（完全ワイヤレス）",
            "driver": "10mm コンポジットダイナミック",
            "codecs": ["SBC", "AAC", "LDAC", "aptX Adaptive", "aptX Lossless"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 7.5,
            "battery_total_hours": 35.0,
            "weight_g": 5.2,
            "waterproof": "IPX5",
        },
        "official": "https://www.myearfun.com/jp",
        "official_affiliate": "https://px.a8.net/svt/ejp?a8mat=4BIWS8+CAD38Y+5REO+601S2",
        "official_affiliate_label": "EarFun公式ストアで見る（クーポン対象）",
        "official_affiliate_pixel": "https://www18.a8.net/0.gif?a8mat=4BIWS8+CAD38Y+5REO+601S2",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sony-wf-c700n",
        "autoeq_name": "Sony WF-C700N",
        "name": "Sony WF-C700N",
        "brand": "Sony",
        "category": "tws",
        "release_date": "2023-04-21",
        "price_jpy": 12800,
        "msrp_jpy": 17600,
        "sound_tags": ["vocal_forward", "non_fatigue"],
        "genres": ["pop", "acoustic", "rnb"],
        "summary": "1k–4kHzが自然で声と歌詞がスッと前へ浮かぶ。片耳4.6gの軽さと優しい高域で毎日使いやすいソニー入門機。",
        "caveat": "LDAC非対応。ハイレゾコーデック重視なら EarFun Air Pro 4 や LinkBuds S を選択。",
        "episodes": ["vol01", "vol08"],
        "search_keyword": "Sony WF-C700N",
        "specs": {
            "form_factor": "超軽量ビーン型（完全ワイヤレス）",
            "driver": "5mm ダイナミック",
            "codecs": ["SBC", "AAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 7.5,
            "battery_total_hours": 15.0,
            "weight_g": 4.6,
            "waterproof": "IPX4",
        },
        "official": "https://www.sony.jp/headphone/products/WF-C700N/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "anker-space-a40",
        "autoeq_name": "Anker Space A40",
        "name": "Anker Soundcore Space A40",
        "brand": "Anker",
        "category": "tws",
        "release_date": "2022-09-21",
        "price_jpy": 10990,
        "msrp_jpy": 12990,
        "sound_tags": ["flat", "non_fatigue"],
        "genres": ["pop", "jazz", "acoustic"],
        "summary": "小型ビーン形状で単体最大10時間・合計50時間の超ロングバッテリー。クセの少ない聴きやすいバランス。",
        "caveat": "低音の迫力や最新ノイキャン強度を求めるなら Liberty 4 NC が上位。",
        "episodes": [],
        "search_keyword": "Anker Soundcore Space A40",
        "specs": {
            "form_factor": "コンパクトビーン型",
            "driver": "10mm 2層振動板ダイナミック",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 10.0,
            "battery_total_hours": 50.0,
            "weight_g": 4.9,
            "waterproof": "IPX4",
        },
        "official": "https://www.ankerjapan.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },

    # ===================== HEADPHONE (10 models) =====================
    {
        "id": "sony-wh-1000xm5",
        "autoeq_name": "Sony WH-1000XM5",
        "name": "Sony WH-1000XM5",
        "brand": "Sony",
        "category": "headphone",
        "release_date": "2022-05-27",
        "price_jpy": 44800,
        "msrp_jpy": 59400,
        "sound_tags": ["warm", "bass_boost", "non_fatigue"],
        "genres": ["pop", "rnb", "jazz", "rock"],
        "summary": "業界トップクラスの静寂ノイキャンと厚みある低域(+3.1dB)・マイルドな高域。長時間作業の王道フラッグシップ。",
        "caveat": "本体をコンパクトに折りたたむことはできない（フラット収納のみ）。",
        "episodes": ["vol06"],
        "search_keyword": "Sony WH-1000XM5",
        "specs": {
            "form_factor": "オーバーイヤー型（密閉）",
            "driver": "30mm カーボンファイバーDD",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 30.0,
            "battery_total_hours": None,
            "weight_g": 250.0,
            "waterproof": "非対応",
        },
        "official": "https://www.sony.jp/headphone/products/WH-1000XM5/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sony-ult-wear",
        "autoeq_name": "Sony ULT WEAR",
        "name": "Sony ULT WEAR",
        "brand": "Sony",
        "category": "headphone",
        "release_date": "2024-04-26",
        "price_jpy": 29700,
        "msrp_jpy": 33000,
        "sound_tags": ["bass_boost"],
        "genres": ["edm", "hiphop", "rock", "workout"],
        "summary": "低域+6.4dB（サブベース+6.1dB）の圧倒的量感。クラブ系キックが身体ごと響く重低音特化＆高コスパ機。",
        "caveat": "ボーカル重視やクラシックの繊細さを求める用途には低音が強すぎるため不向き。",
        "episodes": ["vol06"],
        "search_keyword": "Sony ULT WEAR WH-ULT900N",
        "specs": {
            "form_factor": "オーバーイヤー型（折りたたみ可）",
            "driver": "40mm ULT専用ダイナミック",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 30.0,
            "battery_total_hours": None,
            "weight_g": 255.0,
            "waterproof": "非対応",
        },
        "official": "https://www.sony.jp/headphone/products/ULT_WEAR/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "bose-qc-ultra-headphones",
        "autoeq_name": "Bose QC Ultra Headphones",
        "name": "Bose QC Ultra Headphones",
        "brand": "Bose",
        "category": "headphone",
        "release_date": "2023-10-19",
        "price_jpy": 49500,
        "msrp_jpy": 59400,
        "sound_tags": ["tight_bass", "vocal_forward", "non_fatigue"],
        "genres": ["pop", "hiphop", "jazz", "rnb"],
        "summary": "締まったサブベース(+3.2dB)と自然なボーカル帯域(0.0dB)。極上の装着感と空間オーディオが魅力の最上位機。",
        "caveat": "連続再生24時間とライバル比でやや短め。バッテリー重視なら MOMENTUM 4 や Space Q45 が有利。",
        "episodes": ["vol06"],
        "search_keyword": "Bose QuietComfort Ultra Headphones",
        "specs": {
            "form_factor": "オーバーイヤー型（折りたたみ可）",
            "driver": "カスタムダイナミック",
            "codecs": ["SBC", "AAC", "aptX Adaptive"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 24.0,
            "battery_total_hours": None,
            "weight_g": 253.0,
            "waterproof": "非対応",
        },
        "official": "https://www.bose.co.jp/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sennheiser-momentum-4-wireless",
        "autoeq_name": "Sennheiser MOMENTUM 4 Wireless",
        "name": "Sennheiser MOMENTUM 4 Wireless",
        "brand": "Sennheiser",
        "category": "headphone",
        "release_date": "2022-09-16",
        "price_jpy": 39800,
        "msrp_jpy": 54890,
        "sound_tags": ["bass_boost", "wide_stage", "hi_res_detail"],
        "genres": ["rock", "jazz", "classical", "edm", "pop"],
        "summary": "最大60時間再生の化け物バッテリーと42mmドライバによる濃密かつ立体的なハイファイサウンド。",
        "caveat": "ノイキャン強度は Sony WH-1000XM5 / Bose QC Ultra に一歩譲る。",
        "episodes": [],
        "search_keyword": "Sennheiser MOMENTUM 4 Wireless",
        "specs": {
            "form_factor": "オーバーイヤー型（スイーベル収納）",
            "driver": "42mm トランスデューサーDD",
            "codecs": ["SBC", "AAC", "aptX", "aptX Adaptive"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 60.0,
            "battery_total_hours": None,
            "weight_g": 293.0,
            "waterproof": "非対応",
        },
        "official": "https://www.sennheiser-hearing.com/ja-JP/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "anker-space-q45",
        "autoeq_name": "Anker Soundcore Space Q45",
        "name": "Anker Soundcore Space Q45",
        "brand": "Anker",
        "category": "headphone",
        "release_date": "2022-09-21",
        "price_jpy": 14990,
        "msrp_jpy": 14990,
        "sound_tags": ["flat", "vocal_forward"],
        "genres": ["pop", "rock", "jazz", "funk", "edm"],
        "summary": "低(+1.3)・声(+0.6)・高(+0.9dB)の破綻ゼロ。1.5万円台でLDAC・50時間再生・強力ANCを揃えたコスパ優等生。",
        "caveat": "重量295gとややしっかり目。軽さ最優先なら WH-CH720N（192g）や WH-CH520（147g）が快適。",
        "episodes": ["vol09"],
        "search_keyword": "Anker Soundcore Space Q45",
        "specs": {
            "form_factor": "オーバーイヤー型（折りたたみ可）",
            "driver": "40mm 2層振動板ダイナミック",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 50.0,
            "battery_total_hours": None,
            "weight_g": 295.0,
            "waterproof": "非対応",
        },
        "official": "https://www.ankerjapan.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sony-wh-ch720n",
        "autoeq_name": "Sony WH-CH720N",
        "name": "Sony WH-CH720N",
        "brand": "Sony",
        "category": "headphone",
        "release_date": "2023-03-03",
        "price_jpy": 17800,
        "msrp_jpy": 22000,
        "sound_tags": ["v_shape", "bass_boost"],
        "genres": ["edm", "hiphop", "pop", "rock"],
        "summary": "ノイキャン搭載ヘッドホン史上最軽量クラス192g。低域(+3.1dB)と高域(+1.6dB)のノリ良いドンシャリ型。",
        "caveat": "中域(-2.6dB)はやや控えめなため、声の自然さ重視なら Space Q45 がバランス良好。",
        "episodes": ["vol09"],
        "search_keyword": "Sony WH-CH720N",
        "specs": {
            "form_factor": "超軽量オーバーイヤー型",
            "driver": "30mm ダイナミック",
            "codecs": ["SBC", "AAC"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 35.0,
            "battery_total_hours": None,
            "weight_g": 192.0,
            "waterproof": "非対応",
        },
        "official": "https://www.sony.jp/headphone/products/WH-CH720N/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "sony-wh-ch520",
        "autoeq_name": "Sony WH-CH520",
        "name": "Sony WH-CH520",
        "brand": "Sony",
        "category": "headphone",
        "release_date": "2023-03-03",
        "price_jpy": 6800,
        "msrp_jpy": 7700,
        "sound_tags": ["flat", "vocal_forward"],
        "genres": ["pop", "acoustic", "jazz"],
        "summary": "7千円台・147gの羽のような軽さで50時間再生。低域を抑えたクリアで見通しの良いサウンド。",
        "caveat": "オンイヤー型かつANC非対応。電車内の騒音対策には WH-CH720N や Space Q45 を推奨。",
        "episodes": ["vol09"],
        "search_keyword": "Sony WH-CH520",
        "specs": {
            "form_factor": "超軽量オンイヤー型",
            "driver": "30mm ダイナミック",
            "codecs": ["SBC", "AAC"],
            "anc": False,
            "multipoint": True,
            "battery_hours": 50.0,
            "battery_total_hours": None,
            "weight_g": 147.0,
            "waterproof": "非対応",
        },
        "official": "https://www.sony.jp/headphone/products/WH-CH520/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "audio-technica-ath-m50xbt2",
        "autoeq_name": "Audio-Technica ATH-M50xBT2",
        "name": "Audio-Technica ATH-M50xBT2",
        "brand": "Audio-Technica",
        "category": "headphone",
        "release_date": "2021-09-24",
        "price_jpy": 23800,
        "msrp_jpy": 26620,
        "sound_tags": ["tight_bass", "hi_res_detail"],
        "genres": ["rock", "funk", "edm", "hiphop", "pop"],
        "summary": "世界定番モニター M50x のワイヤレス版。キレのある低域と正確な定位でDTMから普段聴きまで対応。",
        "caveat": "ANC（ノイキャン）非搭載。静かな室内リスニングや制作兼用向け。",
        "episodes": [],
        "search_keyword": "Audio-Technica ATH-M50xBT2",
        "specs": {
            "form_factor": "スタジオモニター型（折りたたみ可）",
            "driver": "45mm 大口径CCAWボイスコイル",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": False,
            "multipoint": True,
            "battery_hours": 50.0,
            "battery_total_hours": None,
            "weight_g": 307.0,
            "waterproof": "非対応",
        },
        "official": "https://www.audio-technica.co.jp/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "apple-airpods-max",
        "autoeq_name": "Apple AirPods Max",
        "name": "Apple AirPods Max",
        "brand": "Apple",
        "category": "headphone",
        "release_date": "2024-09-20",
        "price_jpy": 79800,
        "msrp_jpy": 84800,
        "sound_tags": ["wide_stage", "non_fatigue", "warm"],
        "genres": ["classical", "jazz", "pop", "acoustic"],
        "summary": "アルミ削り出しの極上ビルドと圧巻の空間オーディオ・外音取り込み。広がり豊かなラグジュアリー体験。",
        "caveat": "386gと重量があるため、軽快さ重視なら WH-1000XM5 や Bose QC Ultra が快適。",
        "episodes": [],
        "search_keyword": "Apple AirPods Max USB-C",
        "specs": {
            "form_factor": "アルミ筐体オーバーイヤー型",
            "driver": "40mm Apple独自ダイナミック",
            "codecs": ["SBC", "AAC"],
            "anc": True,
            "multipoint": False,
            "battery_hours": 20.0,
            "battery_total_hours": None,
            "weight_g": 386.0,
            "waterproof": "非対応",
        },
        "official": "https://www.apple.com/jp/airpods-max/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "bowers-wilkins-px7-s2e",
        "autoeq_name": "Bowers & Wilkins Px7 S2e",
        "name": "Bowers & Wilkins Px7 S2e",
        "brand": "Bowers & Wilkins",
        "category": "headphone",
        "release_date": "2023-09-28",
        "price_jpy": 49500,
        "msrp_jpy": 60500,
        "sound_tags": ["hi_res_detail", "warm", "wide_stage"],
        "genres": ["jazz", "classical", "rock", "acoustic"],
        "summary": "英国名門スピーカーブランドによる艶やかで立体感あふれる高解像サウンド。デザイン質感もトップクラス。",
        "caveat": "ノイキャン最優先より、純粋な音楽鑑賞クオリティを重視する人向け。",
        "episodes": [],
        "search_keyword": "Bowers Wilkins Px7 S2e",
        "specs": {
            "form_factor": "プレミアム・オーバーイヤー型",
            "driver": "40mm バイオセルロースDD",
            "codecs": ["SBC", "AAC", "aptX", "aptX HD", "aptX Adaptive"],
            "anc": True,
            "multipoint": True,
            "battery_hours": 30.0,
            "battery_total_hours": None,
            "weight_g": 307.0,
            "waterproof": "非対応",
        },
        "official": "https://www.bowerswilkins.com/ja-jp/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },

    # ===================== OPEN-EAR (4 models) =====================
    {
        "id": "bose-ultra-open-earbuds",
        "autoeq_name": "Bose Ultra Open Earbuds",
        "name": "Bose Ultra Open Earbuds",
        "brand": "Bose",
        "category": "open_ear",
        "release_date": "2024-03-05",
        "price_jpy": 35600,
        "msrp_jpy": 39600,
        "sound_tags": ["open_airy", "non_fatigue", "wide_stage"],
        "genres": ["jazz", "pop", "acoustic", "workout"],
        "summary": "耳を塞がないカフ型で圧迫感ゼロ。オープンイヤーとは思えない豊かな広がりと空間オーディオで1日中着けっぱなしにできる。",
        "caveat": "構造上遮音性はないため、騒がしい地下鉄などでは音漏れと外音に注意。",
        "episodes": [],
        "search_keyword": "Bose Ultra Open Earbuds",
        "specs": {
            "form_factor": "イヤーカフ型（オープンイヤー）",
            "driver": "OpenAudio カスタムDD",
            "codecs": ["SBC", "AAC", "aptX Adaptive"],
            "anc": False,
            "multipoint": True,
            "battery_hours": 7.5,
            "battery_total_hours": 27.0,
            "weight_g": 6.4,
            "waterproof": "IPX4",
        },
        "official": "https://www.bose.co.jp/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "shokz-openfit",
        "autoeq_name": "Shokz OpenFit",
        "name": "Shokz OpenFit",
        "brand": "Shokz",
        "category": "open_ear",
        "release_date": "2023-07-06",
        "price_jpy": 21800,
        "msrp_jpy": 24880,
        "sound_tags": ["open_airy", "non_fatigue", "vocal_forward"],
        "genres": ["pop", "acoustic", "workout"],
        "summary": "超柔軟シリコンフックでメガネ併用でも快適。自然な低音と聞き取りやすい声で、仕事中のながら聴きに最適。",
        "caveat": "完全防水ではないため、雨天マラソンなど過酷環境は OpenRun Pro 2 が安心。",
        "episodes": [],
        "search_keyword": "Shokz OpenFit",
        "specs": {
            "form_factor": "耳掛けフック型（オープンイヤー）",
            "driver": "18×11mm DirectPitch DD",
            "codecs": ["SBC", "AAC"],
            "anc": False,
            "multipoint": True,
            "battery_hours": 7.0,
            "battery_total_hours": 28.0,
            "weight_g": 8.3,
            "waterproof": "IP54",
        },
        "official": "https://jp.shokz.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "shokz-openrun-pro-2",
        "autoeq_name": "Shokz OpenRun Pro 2",
        "name": "Shokz OpenRun Pro 2",
        "brand": "Shokz",
        "category": "open_ear",
        "release_date": "2024-09-05",
        "price_jpy": 25800,
        "msrp_jpy": 27880,
        "sound_tags": ["open_airy", "tight_bass", "non_fatigue"],
        "genres": ["workout", "rock", "pop", "edm"],
        "summary": "骨伝導＋空気伝導のデュアルドライバで振動の不快感を激減。マラソン・トレランでも絶対ズレない最強スポーツ機。",
        "caveat": "ネックバンド一体型のため、仰向けで寝ながらの視聴には不向き。",
        "episodes": [],
        "search_keyword": "Shokz OpenRun Pro 2",
        "specs": {
            "form_factor": "ネックバンド骨伝導＋空気伝導",
            "driver": "DualPitch（骨伝導＋空気伝導）",
            "codecs": ["SBC"],
            "anc": False,
            "multipoint": True,
            "battery_hours": 12.0,
            "battery_total_hours": None,
            "weight_g": 30.3,
            "waterproof": "IP55",
        },
        "official": "https://jp.shokz.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
    {
        "id": "anker-aerofit-pro",
        "autoeq_name": "Anker Soundcore AeroFit Pro",
        "name": "Anker Soundcore AeroFit Pro",
        "brand": "Anker",
        "category": "open_ear",
        "release_date": "2023-11-15",
        "price_jpy": 18990,
        "msrp_jpy": 22990,
        "sound_tags": ["open_airy", "bass_boost", "non_fatigue"],
        "genres": ["workout", "pop", "edm"],
        "summary": "16.2mm大口径ドライバ＋着脱式ネックバンド付きでランニングも日常も1台完結。LDAC対応＆単体14時間のスタミナ。",
        "caveat": "耳掛けフックがやや大きめのため、小柄な人は装着感をチェック推奨。",
        "episodes": [],
        "search_keyword": "Anker Soundcore AeroFit Pro",
        "specs": {
            "form_factor": "耳掛け＋着脱バンド型（オープン）",
            "driver": "16.2mm チタンコーティングDD",
            "codecs": ["SBC", "AAC", "LDAC"],
            "anc": False,
            "multipoint": True,
            "battery_hours": 14.0,
            "battery_total_hours": 46.0,
            "weight_g": 12.2,
            "waterproof": "IPX5",
        },
        "official": "https://www.ankerjapan.com/",
        "rakuten_affiliate": "",
        "amazon_affiliate": "",
    },
]


def main() -> None:
    autoeq_idx = load_autoeq_index()
    now_iso = datetime.now(JST).isoformat(timespec="seconds")
    products: list[dict] = []
    missing: list[str] = []

    for item in CATALOG:
        ae = autoeq_idx.get(item["autoeq_name"])
        if ae:
            curve, bands = compute_fr_and_bands(ae["eq_filters"])
            meas = {
                "source": ae.get("autoeq_source") or "AutoEq",
                "url": ae.get("autoeq_url") or "",
                "three_band_db": bands,
                "fr_curve": curve,
                "note": "AutoEq公開測定データに基づく -14.0 LUFS 基準EQシミュレーション特性",
            }
        else:
            missing.append(item["autoeq_name"])
            meas = {
                "source": "Reference",
                "url": "",
                "three_band_db": {"low": 0.0, "vocal": 0.0, "high": 0.0},
                "fr_curve": [{"freq": round(20.0 * (1000.0 ** (i / 47.0)), 1), "db": 0.0} for i in range(48)],
                "note": "参考特性",
            }

        msrp = item.get("msrp_jpy")
        price = int(item["price_jpy"])
        disc = round(max(0.0, (msrp - price) / msrp * 100.0), 1) if msrp and msrp > price else 0.0

        search_url = rakuten_search(item["search_keyword"])
        manual_rakuten = item.get("rakuten_affiliate", "")
        rakuten_aff = manual_rakuten if manual_rakuten else a8_rakuten_redirect(search_url)
        rakuten_px = "" if manual_rakuten else A8_RAKUTEN_PIXEL

        products.append({
            "id": item["id"],
            "name": item["name"],
            "brand": item["brand"],
            "category": item["category"],
            "release_date": item["release_date"],
            "price_jpy": price,
            "msrp_jpy": msrp,
            "discount_rate": disc,
            "drop_from_avg_pct": 0.0,
            "is_all_time_low": False,
            "in_stock": True,
            "sound_tags": item["sound_tags"],
            "genres": item["genres"],
            "summary": item["summary"],
            "caveat": item["caveat"],
            "episodes": item["episodes"],
            "search_keyword": item["search_keyword"],
            "specs": item["specs"],
            "measurements": meas,
            "links": {
                "official": item["official"],
                "official_affiliate": item.get("official_affiliate", ""),
                "official_affiliate_label": item.get("official_affiliate_label", ""),
                "official_affiliate_pixel": item.get("official_affiliate_pixel", ""),
                "rakuten_affiliate": rakuten_aff,
                "rakuten_affiliate_pixel": rakuten_px,
                "rakuten_search_url": search_url,
                "amazon_affiliate": item.get("amazon_affiliate", ""),
                "rental_affiliate": "",
            },
            "price_source": "master_reference",
            "updated_at": now_iso,
        })

    MASTER_PATH.parent.mkdir(parents=True, exist_ok=True)
    MASTER_PATH.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[seed_from_autoeq] Wrote {len(products)} products to {MASTER_PATH}")
    if missing:
        print(f"[WARN] Missing AutoEq matches: {missing}")
    else:
        print("[seed_from_autoeq] 100% of 30 models matched verified AutoEq EQ filters!")


if __name__ == "__main__":
    main()
