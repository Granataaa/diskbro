import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

import { endSession } from "../src/auth/session";

// jsdom has no `scrollIntoView`, and its `scrollTo` only prints an error.
Element.prototype.scrollIntoView = () => {};
window.scrollTo = () => {};

afterEach(() => {
  // Testing Library only cleans up by itself when Vitest globals are on.
  cleanup();
  // No test starts with the login of the one before.
  endSession();
});
