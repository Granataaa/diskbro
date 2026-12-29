import { useId } from "react";

const STARS = [1, 2, 3, 4, 5];
const STAR_PATH = "M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5-5.9-3.2-5.9 3.2 1.2-6.5L2.5 9.4l6.6-.9z";

type StarInputProps = {
  /** `null` when no star is chosen. */
  value: number | null;
  onChange: (value: number) => void;
};

/**
 * Five stars, each with one radio button over each half, so that the browser gives the keyboard
 * and the screen reader support.
 *
 * `RatingRequest` in `backend/schemas/rating.py` accepts the same values, from 0.5 to 5 in steps of
 * 0.5: change them together.
 */
export function StarInput({ value, onChange }: StarInputProps) {
  const name = useId();

  function renderHalf(score: number, position: string) {
    return (
      <input
        type="radio"
        name={name}
        aria-label={scoreName(score)}
        checked={value === score}
        onChange={() => onChange(score)}
        className={`absolute inset-y-0 w-1/2 cursor-pointer appearance-none rounded focus-visible:outline-2 focus-visible:outline-indigo-700 ${position}`}
      />
    );
  }

  return (
    <fieldset>
      <legend>Your rating</legend>
      <div className="mt-1 flex flex-wrap items-center gap-x-3">
        <div className="flex">
          {STARS.map((star) => (
            <div key={star} className="relative size-12">
              <Star fill={fillOf(star, value ?? 0)} />
              {renderHalf(star - 0.5, "left-0")}
              {renderHalf(star, "right-0")}
            </div>
          ))}
        </div>
        {value !== null && <p>{scoreName(value)}</p>}
      </div>
    </fieldset>
  );
}

type Fill = "empty" | "half" | "full";

function fillOf(star: number, value: number): Fill {
  if (value >= star) return "full";
  return value === star - 0.5 ? "half" : "empty";
}

function Star({ fill }: { fill: Fill }) {
  return (
    <>
      <svg viewBox="0 0 24 24" aria-hidden="true" className="absolute inset-0 size-full">
        <path d={STAR_PATH} className="fill-none stroke-gray-500" />
      </svg>
      {fill !== "empty" && (
        // Half as wide, the view box cuts the star in the middle.
        <svg
          viewBox={fill === "half" ? "0 0 12 24" : "0 0 24 24"}
          aria-hidden="true"
          className={`absolute inset-y-0 left-0 h-full ${fill === "half" ? "w-1/2" : "w-full"}`}
        >
          <path d={STAR_PATH} className="fill-amber-500 stroke-amber-600" />
        </svg>
      )}
    </>
  );
}

function scoreName(score: number): string {
  return `${score} ${score === 1 ? "star" : "stars"}`;
}
