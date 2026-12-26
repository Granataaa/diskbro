import type { ReactNode } from "react";

import { ApiError } from "../api/client";

type AuthFormProps = {
  /** Also the text of the submit button. */
  title: string;
  notice?: string;
  /** What the last submit threw, or `null`. */
  error: unknown;
  /** The message for each status code. Any other error has a general one. */
  errorTexts: Record<number, string>;
  isSending: boolean;
  onSubmit: () => void;
  footer: ReactNode;
  children: ReactNode;
};

/** What the login and registration pages have in common. */
export function AuthForm({
  title,
  notice,
  error,
  errorTexts,
  isSending,
  onSubmit,
  footer,
  children,
}: AuthFormProps) {
  const hasError = error !== null;

  return (
    <div className="mx-auto max-w-sm">
      <h1 className="text-2xl font-bold">{title}</h1>
      {notice && !hasError && (
        <p role="status" className="mt-4 rounded bg-indigo-50 px-3 py-2 text-indigo-900">
          {notice}
        </p>
      )}
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit();
        }}
        className="mt-6 space-y-4"
      >
        {children}
        {hasError && (
          <p role="alert" className="rounded bg-red-50 px-3 py-2 text-red-700">
            {errorText(error, errorTexts)}
          </p>
        )}
        {/* Not `disabled`, which would take the keyboard focus away from the button. `useSubmit`
            ignores a second submit, also from the Enter key. */}
        <button
          type="submit"
          aria-disabled={isSending}
          className="w-full rounded bg-indigo-700 px-4 py-2 font-bold text-white hover:bg-indigo-800 aria-disabled:opacity-60"
        >
          {title}
        </button>
      </form>
      <p className="mt-6">{footer}</p>
    </div>
  );
}

function errorText(error: unknown, errorTexts: Record<number, string>): string {
  const text = error instanceof ApiError ? errorTexts[error.status] : undefined;
  return text ?? "Something went wrong, please try again";
}
