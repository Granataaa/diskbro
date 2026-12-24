type ShowPasswordButtonProps = {
  isVisible: boolean;
  onToggle: () => void;
};

/** One button for all the password fields of a page, which keeps `isVisible`. */
export function ShowPasswordButton({ isVisible, onToggle }: ShowPasswordButtonProps) {
  return (
    <button type="button" onClick={onToggle} className="text-indigo-700 hover:underline">
      {isVisible ? "Hide password" : "Show password"}
    </button>
  );
}
