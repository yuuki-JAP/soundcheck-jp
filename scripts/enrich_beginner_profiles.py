"""
全収録モデルへ「初心者向け・所持欲・ライフスタイル」プロフィールを自動付与するスクリプト。

e☆イヤホン級の網羅スペックを保持したまま、ガジェットに詳しくない層でも
「Apple系統一 / みんなと同じ王道 / 人と被らないセンス系 / 初心者コスパ」
で直感的に選べるよう、ブランド・形状・価格・コーデック・重量から誠実に分類する。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER_PATH = ROOT / "data" / "master" / "products_master.json"

MAINSTREAM_BRANDS = {"Apple", "Sony", "Bose", "Anker", "JBL", "Beats", "Sennheiser", "Technics", "Shokz", "Audio-Technica"}
UNIQUE_BRANDS = {
    "Nothing", "CMF by Nothing", "Marshall", "Bang & Olufsen", "Bowers & Wilkins",
    "Meze Audio", "Devialet", "Noble Audio", "final", "MOONDROP", "Truthear",
    "SIMGOT", "7Hz", "TANGZU", "KZ", "Kiwi Ears", "LETSHUOER", "FiiO",
    "AFUL", "TANCHJIM", "DUNU", "THIEAUDIO", "AVIOT", "HUAWEI", "Denon", "Edifier",
}
LUXURY_BRANDS = {"Bowers & Wilkins", "Bang & Olufsen", "Devialet", "Meze Audio", "Noble Audio"}
RETRO_BRANDS = {"Marshall", "Meze Audio", "AKG", "beyerdynamic"}


def weight_feel_ja(weight_g: float, category: str) -> str:
    if category in ("tws", "open_ear", "iem"):
        if weight_g <= 5.0:
            return f"片耳 {weight_g}g（1円玉5枚より軽い・つけているのを忘れる軽さ）"
        if weight_g <= 7.5:
            return f"片耳 {weight_g}g（100円玉1.5枚分ほど・標準的で安定感あり）"
        if weight_g <= 15.0:
            return f"約 {weight_g}g（しっかりした装着感・有線/耳掛け標準）"
        return f"約 {weight_g}g（ケーブル込み・堅牢なつくり）"
    if weight_g <= 210:
        return f"約 {weight_g:.0f}g（スマホ1台分くらい・ヘッドホンとしては超軽量）"
    if weight_g <= 280:
        return f"約 {weight_g:.0f}g（標準的な軽さ・長時間でも疲れにくい）"
    return f"約 {weight_g:.0f}g（ずっしり高級感あり・据え置き/短時間リスニング向き）"


def classify_product(p: dict) -> dict:
    brand = p["brand"]
    cat = p["category"]
    price = int(p["price_jpy"])
    specs = p.get("specs") or {}
    codecs = specs.get("codecs") or []
    form = str(specs.get("form_factor", ""))
    driver = str(specs.get("driver", ""))
    weight_g = float(specs.get("weight_g") or 0)
    in_stock = p.get("in_stock", True) is not False

    is_wired = cat == "iem" or specs.get("battery_hours", 1) == 0 or any("有線" in c for c in codecs)
    is_open_back = "開放" in form
    needs_amp = "250Ω" in driver or "300Ω" in driver or "62Ω" in driver or "6.3mm標準プラグ" in " ".join(codecs)

    # 1. iPhone 相性
    if brand in ("Apple", "Beats"):
        iphone_fit = "best"
    elif is_wired:
        iphone_fit = "wired_adapter"
    elif "SSC" in codecs:
        iphone_fit = "android_best"
    elif "LDAC" in codecs or "aptX Lossless" in codecs:
        iphone_fit = "good" if price <= 40000 else "android_best"
    else:
        iphone_fit = "good"

    # 2. 街での被り度（希少性）
    if brand in ("Apple", "Sony", "Anker", "Bose", "Beats") and not is_wired:
        rarity = "mainstream"
    elif brand in UNIQUE_BRANDS or is_wired:
        rarity = "unique"
    else:
        rarity = "balanced"

    # 3. ファッション・デザイン系統
    if brand in LUXURY_BRANDS:
        style_vibe = "luxury"
    elif brand in RETRO_BRANDS:
        style_vibe = "retro_rock"
    elif cat == "open_ear" or "workout" in (p.get("genres") or []) and brand in ("Shokz", "Beats", "JBL"):
        style_vibe = "sport"
    elif brand in ("Nothing", "CMF by Nothing", "JBL", "Beats", "Samsung"):
        style_vibe = "street"
    elif is_wired and brand not in ("Apple", "Sony"):
        style_vibe = "audiophile"
    else:
        style_vibe = "minimal"

    # 4. 初心者向け扱いやすさ
    if needs_amp:
        ease_of_use = "enthusiast"
    elif is_wired:
        ease_of_use = "intermediate"
    else:
        ease_of_use = "easy"

    # 5. 4大ペルソナ（気分・スタンス）
    personas: list[str] = []
    if brand in ("Apple", "Beats") or (not is_wired and brand in ("Sony", "Bose", "HUAWEI", "Nothing") and iphone_fit in ("best", "good")):
        if brand in ("Apple", "Beats"):
            personas.append("apple_fit")
        elif cat in ("tws", "headphone") and brand in ("Sony", "Bose", "Nothing") and in_stock:
            personas.append("apple_fit")
    if rarity == "mainstream" or brand in ("Sennheiser", "Technics", "JBL", "Shokz"):
        personas.append("mainstream")
    if rarity == "unique" or style_vibe in ("luxury", "retro_rock", "street", "audiophile"):
        personas.append("unique_style")
    if price <= 15000 and ease_of_use in ("easy", "intermediate") and in_stock:
        personas.append("beginner_value")

    # 6. 音漏れ・メガネ実用ガイド（e☆イヤホン級の分かりやすい実用翻訳）
    if is_open_back:
        sound_leak = "大きい（開放型のため室内専用・電車やカフェはNG）"
    elif cat == "open_ear":
        sound_leak = "ややあり（大音量でなければ周囲にはほぼ聴こえない）"
    elif "インナーイヤー" in form:
        sound_leak = "少しあり（静かな図書館では音量控えめが安心）"
    else:
        sound_leak = "ほぼなし（カナル/密閉型のため電車・カフェでも安心）"

    if cat == "headphone":
        glasses_fit = "標準〜やや干渉（長時間は側圧の軽いモデルやイヤホンが快適）"
    elif "耳掛け" in form:
        glasses_fit = "やや注意（メガネのツルと重なるため細めフレームが快適）"
    else:
        glasses_fit = "干渉なし ◎（メガネ・サングラス着用でも完全快適）"

    return {
        "personas": personas,
        "iphone_fit": iphone_fit,
        "rarity": rarity,
        "style_vibe": style_vibe,
        "ease_of_use": ease_of_use,
        "practical": {
            "sound_leak": sound_leak,
            "glasses_fit": glasses_fit,
            "weight_feel": weight_feel_ja(weight_g, cat),
        },
    }


def enrich_master(master_path: Path = MASTER_PATH) -> int:
    products = json.loads(master_path.read_text(encoding="utf-8"))
    for p in products:
        p["profile"] = classify_product(p)
    master_path.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(products)


if __name__ == "__main__":
    n = enrich_master()
    print(f"[enrich_beginner_profiles] OK: enriched {n} models with lifestyle & beginner profiles")
