export const USERNAME_RULE = "3 to 30 characters: letters A-Z, digits, _ and -";
export const PASSWORD_RULE =
  "8 to 64 characters, with at least one capital letter and one special character";

/** The message of the first registration rule that the username breaks, or `null`. */
export function checkUsername(username: string): string | null {
  if (!hasLengthBetween(username, 3, 30)) return "The username needs 3 to 30 characters";
  if (!/^[A-Za-z0-9_-]+$/.test(username)) {
    return "The username can only contain letters A-Z, digits, _ and -";
  }
  return null;
}

/**
 * The message of the first registration rule that the password breaks, or `null`. The rules are
 * those of `backend/schemas/auth.py`: change them together.
 */
export function checkPassword(password: string): string | null {
  if (!hasLengthBetween(password, 8, 64)) return "The password needs 8 to 64 characters";
  if (!/\p{Lu}/u.test(password)) return "The password needs at least one capital letter";
  // Not a letter, an accent, a digit or a space. \p{M} is an accent stored as a character of its
  // own: "é" can also be "e" followed by an accent.
  if (!/[^\p{L}\p{M}\p{Nd}\p{Z}]/u.test(password)) {
    return "The password needs at least one special character";
  }
  return null;
}

/** Counts characters as the backend does: `text.length` would count an emoji as two. */
function hasLengthBetween(text: string, min: number, max: number): boolean {
  const length = [...text].length;
  return length >= min && length <= max;
}
