export function TryAgainButton({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="mt-4 rounded bg-indigo-700 px-4 py-2 font-bold text-white hover:bg-indigo-800"
    >
      Try again
    </button>
  );
}
