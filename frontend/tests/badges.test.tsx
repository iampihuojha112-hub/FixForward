import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { PriorityBadge, StatusBadge } from "../src/components/Badges";
import en from "../messages/en.json"; import hi from "../messages/hi.json";

const wrap = (ui: React.ReactNode, locale: string, messages: any) => render(<NextIntlClientProvider locale={locale} messages={messages}>{ui}</NextIntlClientProvider>);

describe("badges follow the selected language", () => {
  it("English", () => { wrap(<><StatusBadge value="in_progress" /><PriorityBadge value="critical" /></>, "en", en); expect(screen.getByText("In progress")).toBeTruthy(); expect(screen.getByText("Critical")).toBeTruthy(); });
  it("Hindi", () => { wrap(<StatusBadge value="resolved" />, "hi", hi); expect(screen.getByText("हल हुई")).toBeTruthy(); });
});
