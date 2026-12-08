import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { ChatMessage } from "./ChatMessage";

test("renders assistant headings, bold, and ordered and unordered lists", () => {
  const { container } = render(
    <ChatMessage
      message={{
        role: "assistant",
        content:
          "## Soil care\n\nUse **healthy soil**.\n\n1. Check drainage.\n2. Observe moisture.\n\n- Ask an expert.\n- Keep notes.",
      }}
    />,
  );
  expect(
    screen.getByRole("heading", { name: "Soil care" }),
  ).toBeInTheDocument();
  expect(container.querySelector("strong")).toHaveTextContent("healthy soil");
  expect(container.querySelectorAll("ol li")).toHaveLength(2);
  expect(container.querySelectorAll("ul li")).toHaveLength(2);
});

test("does not execute HTML, load model-provided images, or allow javascript links", () => {
  const { container } = render(
    <ChatMessage
      message={{
        role: "assistant",
        content:
          '<script>alert(1)</script>\n\n<img src="https://example.test/tracker" />\n\n![tracker](https://example.test/pixel)\n\n[unsafe](javascript:alert%281%29)',
      }}
    />,
  );
  expect(container.querySelector("script")).toBeNull();
  expect(container.querySelector("img")).toBeNull();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

test("keeps user input literal and opens safe answer links separately", () => {
  const { rerender } = render(
    <ChatMessage message={{ role: "user", content: "**My question**" }} />,
  );
  expect(screen.getByText("**My question**")).toBeInTheDocument();
  rerender(
    <ChatMessage
      message={{
        role: "assistant",
        content: "[Reference](https://example.org)",
      }}
    />,
  );
  expect(screen.getByRole("link")).toHaveAttribute(
    "rel",
    "noopener noreferrer",
  );
  expect(screen.getByRole("link")).toHaveAttribute("target", "_blank");
});
