import { describe, expect, it } from "vitest";
import { LANG_CODES } from "./types";
import {
  ADD_MED_WORDS, DOCK_WORDS, HISTORY_WORDS, MEMORY_WORDS, PACK_WORDS, SETUP_WORDS,
  addMedWords, dockWords, historyWords, memoryWords, packWords, setupWords,
} from "./words";

const TABLES = { MEMORY_WORDS, ADD_MED_WORDS, PACK_WORDS, DOCK_WORDS, SETUP_WORDS, HISTORY_WORDS };

describe("page words in every language", () => {
  it("has every page's words in every language", () => {
    for (const [name, table] of Object.entries(TABLES)) {
      expect(Object.keys(table).sort(), name).toEqual([...LANG_CODES].sort());
    }
  });

  it("speaks Kannada, Telugu and Malayalam in their own script, not English", () => {
    expect(dockWords("kn").send).toBe("ಕಳುಹಿಸಿ");
    expect(dockWords("te").send).toBe("పంపండి");
    expect(dockWords("ml").send).toBe("അയയ്ക്കുക");
    for (const lang of ["kn", "te", "ml"] as const) {
      expect(memoryWords(lang).memoryTitle).not.toBe(memoryWords("en").memoryTitle);
      expect(addMedWords(lang).title).not.toBe(addMedWords("en").title);
      expect(packWords(lang).title).not.toBe(packWords("en").title);
      expect(setupWords(lang).done).not.toBe(setupWords("en").done);
      expect(historyWords(lang).title).not.toBe(historyWords("en").title);
      expect(historyWords(lang).sub("Amma")).toContain("Amma");
    }
  });

  it("falls back to English for languages the site does not speak", () => {
    expect(historyWords("fr")).toBe(HISTORY_WORDS.en);
    expect(historyWords(null)).toBe(HISTORY_WORDS.en);
  });
});
