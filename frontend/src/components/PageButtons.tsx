type PageButtonsProps = {
  page: number;
  pageCount: number;
  /** True while the albums on the page are those of an earlier search, filter or page. */
  isLoading: boolean;
  onChange: (page: number) => void;
};

export function PageButtons({ page, pageCount, isLoading, onChange }: PageButtonsProps) {
  return (
    <div className="mt-8 flex items-center justify-center gap-4">
      <PageButton
        name="Previous"
        isDisabled={isLoading || page <= 1}
        onClick={() => onChange(page - 1)}
      />
      <p>
        Page {page} of {pageCount}
      </p>
      <PageButton
        name="Next"
        isDisabled={isLoading || page >= pageCount}
        onClick={() => onChange(page + 1)}
      />
    </div>
  );
}

type PageButtonProps = {
  name: string;
  isDisabled: boolean;
  onClick: () => void;
};

/** Not `disabled`, which would take the keyboard focus away from the button. */
function PageButton({ name, isDisabled, onClick }: PageButtonProps) {
  return (
    <button
      type="button"
      aria-disabled={isDisabled}
      onClick={() => {
        if (!isDisabled) onClick();
      }}
      className="rounded border border-gray-400 bg-white px-4 py-2 hover:bg-gray-100 aria-disabled:opacity-60"
    >
      {name}
    </button>
  );
}
