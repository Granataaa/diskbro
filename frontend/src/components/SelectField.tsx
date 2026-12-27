import { useId } from "react";

type SelectFieldProps = {
  label: string;
  /** Empty when "All" is selected. */
  value: string;
  values: string[];
  onChange: (value: string) => void;
};

export function SelectField({ label, value, values, onChange }: SelectFieldProps) {
  const id = useId();
  // A value that is not in the list, or not yet, must still show as selected.
  const options = value === "" || values.includes(value) ? values : [value, ...values];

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
        <option value="">All</option>
        {options.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </div>
  );
}
