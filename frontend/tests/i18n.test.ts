import { describe, expect, it } from "vitest";
import en from "../messages/en.json"; import hi from "../messages/hi.json"; import kn from "../messages/kn.json";

const flat = (o: any, p = ""): Record<string, string> => Object.entries(o).reduce((a, [k, v]) =>
  typeof v === "object" ? { ...a, ...flat(v, `${p}${k}.`) } : { ...a, [`${p}${k}`]: v as string }, {});

describe("translations", () => {
  const E = flat(en);
  for (const [name, m] of [["hi", hi], ["kn", kn]] as const) {
    it(`${name} has exactly the same keys as English`, () => { expect(Object.keys(flat(m)).sort()).toEqual(Object.keys(E).sort()); });
    it(`${name} has no empty values`, () => { expect(Object.values(flat(m)).filter(v => !v.trim())).toEqual([]); });
    it(`${name} actually uses its own script`, () => {
      const script = name === "hi" ? /[\u0900-\u097F]/ : /[\u0C80-\u0CFF]/;
      expect(script.test(flat(m)["hero.title"])).toBe(true);
    });
  }
});
