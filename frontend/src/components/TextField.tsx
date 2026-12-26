import { type ComponentProps, useId } from "react";

type TextFieldProps = Omit<
  ComponentProps<"input">,
  "id" | "className" | "aria-describedby" | "aria-invalid"
> & {
  label: string;
  hint?: string;
  error?: string | null;
};

export function TextField({ label, hint, error, ...inputProps }: TextFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint && hintId, error && errorId].filter(Boolean).join(" ");

  return (
    <div>
      <label htmlFor={id} className="font-bold">
        {label}
      </label>
      {/* No spell check: some browsers send the text to an online service, and a password that is
          shown is text like any other. */}
      <input
        autoCapitalize="none"
        spellCheck={false}
        {...inputProps}
        id={id}
        aria-describedby={describedBy || undefined}
        aria-invalid={error ? true : undefined}
        className="mt-1 block w-full rounded border border-gray-400 bg-white px-3 py-2 aria-invalid:border-red-700"
      />
      {hint && (
        <p id={hintId} className="mt-1 text-sm text-gray-600">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} role="alert" className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
