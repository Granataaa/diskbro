import { describe, expect, it } from "vitest";

import { checkPassword, checkUsername } from "./rules";

// The same usernames and passwords as in tests/test_auth.py, so that page and backend agree.

describe("checkUsername", () => {
  it.each(["abc", "a".repeat(30), "Miles_Davis-59"])("accepts %j", (username) => {
    expect(checkUsername(username)).toBeNull();
  });

  it.each(["ab", "a".repeat(31)])("refuses %j because of its length", (username) => {
    expect(checkUsername(username)).toBe("The username needs 3 to 30 characters");
  });

  it.each(["alice rossi", "josé", "alice@mail.com", " alice", "alice\n"])(
    "refuses %j because of its characters",
    (username) => {
      expect(checkUsername(username)).toBe(
        "The username can only contain letters A-Z, digits, _ and -",
      );
    },
  );
});

describe("checkPassword", () => {
  it.each([
    ["a common password", "Bluetrain!"],
    ["8 characters", "Blue-tr8"],
    ["64 characters", "B!" + "a".repeat(62)],
    ["an accented capital letter", "Élan vital!"],
    ["64 characters with an emoji", "B🎵" + "a".repeat(62)],
  ])("accepts %s", (_case, password) => {
    expect(checkPassword(password)).toBeNull();
  });

  it.each([
    ["5 characters", "Blue!"],
    ["7 characters", "Bluetr!"],
    ["65 characters", "B!" + "a".repeat(63)],
  ])("refuses %s", (_case, password) => {
    expect(checkPassword(password)).toBe("The password needs 8 to 64 characters");
  });

  it("refuses a password without a capital letter", () => {
    expect(checkPassword("bluetrain!")).toBe("The password needs at least one capital letter");
  });

  it.each([
    ["a digit", "Bluetrain1"],
    ["a space", "Blue Train"],
    ["an accented letter", "Bluetrain\u00e9"],
    ["a letter and a separate accent", "Bluetraine\u0301"],
  ])("does not count %s as a special character", (_case, password) => {
    expect(checkPassword(password)).toBe("The password needs at least one special character");
  });
});
