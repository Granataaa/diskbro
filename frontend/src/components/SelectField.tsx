import { useId } from "react";

type SelectOption = { value: string; label: string };

type SelectFieldProps = {
  label: string;
  /** Empty when "All" is selected. */
  value: string;
  /** A plain string is both the value and the label of its option. */
  values: (string | SelectOption)[];
  /** Whether "All" comes first. */
  hasAll?: boolean;
  onChange: (value: string) => void;
};

export function SelectField({ label, value, values, hasAll = true, onChange }: SelectFieldProps) {
  const id = useId();
  const options = values.map((option) =>
    typeof option === "string" ? { value: option, label: option } : option,
  );
  // A value that is not in the list, or not yet, must still show as selected.
  if (value !== "" && !options.some((option) => option.value === value)) {
    options.unshift({ value, label: value });
  }

  return (
    <div>
      <label htmlFor={id} className="font-bold">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 block w-full rounded border border-gray-400 bg-white px-3 py-2"
      >
        {hasAll && <option value="">All</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}
