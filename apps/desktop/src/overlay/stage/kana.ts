import type { Vowel } from './types';

/** Kana → vowel (romaji's last vowel). Katakana is folded to hiragana. */
const KANA_TO_VOWEL: Record<string, Vowel> = {};

const ROWS: Array<[string, string]> = [
  ['あ', 'a'], ['い', 'i'], ['う', 'u'], ['え', 'e'], ['お', 'o'],
  ['か', 'ka'], ['き', 'ki'], ['く', 'ku'], ['け', 'ke'], ['こ', 'ko'],
  ['さ', 'sa'], ['し', 'shi'], ['す', 'su'], ['せ', 'se'], ['そ', 'so'],
  ['た', 'ta'], ['ち', 'chi'], ['つ', 'tsu'], ['て', 'te'], ['と', 'to'],
  ['な', 'na'], ['に', 'ni'], ['ぬ', 'nu'], ['ね', 'ne'], ['の', 'no'],
  ['は', 'ha'], ['ひ', 'hi'], ['ふ', 'fu'], ['へ', 'he'], ['ほ', 'ho'],
  ['ま', 'ma'], ['み', 'mi'], ['む', 'mu'], ['め', 'me'], ['も', 'mo'],
  ['や', 'ya'], ['ゆ', 'yu'], ['よ', 'yo'],
  ['ら', 'ra'], ['り', 'ri'], ['る', 'ru'], ['れ', 're'], ['ろ', 'ro'],
  ['わ', 'wa'], ['ゐ', 'i'], ['ゑ', 'e'], ['を', 'o'],
  ['が', 'ga'], ['ぎ', 'gi'], ['ぐ', 'gu'], ['げ', 'ge'], ['ご', 'go'],
  ['ざ', 'za'], ['じ', 'ji'], ['ず', 'zu'], ['ぜ', 'ze'], ['ぞ', 'zo'],
  ['だ', 'da'], ['ぢ', 'ji'], ['づ', 'zu'], ['で', 'de'], ['ど', 'do'],
  ['ば', 'ba'], ['び', 'bi'], ['ぶ', 'bu'], ['べ', 'be'], ['ぼ', 'bo'],
  ['ぱ', 'pa'], ['ぴ', 'pi'], ['ぷ', 'pu'], ['ぺ', 'pe'], ['ぽ', 'po'],
  ['ぁ', 'a'], ['ぃ', 'i'], ['ぅ', 'u'], ['ぇ', 'e'], ['ぉ', 'o'],
  ['ゃ', 'a'], ['ゅ', 'u'], ['ょ', 'o'], ['ゎ', 'a'],
];

for (const [kana, romaji] of ROWS) {
  const last = romaji[romaji.length - 1] as Vowel;
  KANA_TO_VOWEL[kana] = last;
}

const DIGRAPH: Record<string, Vowel> = { ゃ: 'a', ゅ: 'u', ょ: 'o' };

function foldKatakana(ch: string): string {
  const code = ch.charCodeAt(0);
  // Katakana ァ..ヶ → Hiragana ぁ..ゖ
  if (code >= 0x30a1 && code <= 0x30f6) {
    return String.fromCharCode(code - 0x60);
  }
  return ch;
}

/**
 * Rough Japanese text → vowel track for lip sync. Kanji are skipped (they are
 * not pronounceable without a dictionary); timing is distributed evenly over
 * the produced mora, which is good enough for stylised anime lip sync.
 */
export function textToVowels(text: string): Vowel[] {
  const out: Vowel[] = [];
  for (const raw of Array.from(text)) {
    const ch = foldKatakana(raw);
    if (ch === 'ー' || ch === '−' || ch === '～') {
      if (out.length) out.push(out[out.length - 1]);
      continue;
    }
    if (ch === 'っ' || ch === 'ッ' || ch === 'ん' || ch === 'ン' || ch === 'ゔ') {
      // small tsu = pause, n = no vowel shape
      continue;
    }
    const v = KANA_TO_VOWEL[ch];
    if (!v) continue;
    if (DIGRAPH[ch] && out.length && out[out.length - 1] === 'i') {
      out[out.length - 1] = DIGRAPH[ch];
    } else {
      out.push(v);
    }
  }
  return out;
}

export const VOWEL_OPEN: Record<Vowel, number> = { a: 1.0, i: 0.55, u: 0.42, e: 0.68, o: 0.72 };
