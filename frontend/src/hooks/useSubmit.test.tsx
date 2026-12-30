import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { useSubmit } from "./useSubmit";

function SendButton({ action }: { action: () => Promise<void> }) {
  const { isSending, error, submit } = useSubmit(action);
  return (
    <>
      <button type="button" aria-disabled={isSending} onClick={submit}>
        Send
      </button>
      {error instanceof Error && <p>{error.message}</p>}
    </>
  );
}

function sendButton() {
  return screen.getByRole("button", { name: "Send" });
}

it("sends once when the button is clicked twice in the same tick", async () => {
  let finish = () => {};
  const action = vi.fn(() => new Promise<void>((resolve) => (finish = resolve)));
  render(<SendButton action={action} />);

  // In one `act`, because `fireEvent.click` would render the page before the next click.
  act(() => {
    sendButton().click();
    sendButton().click();
  });

  expect(action).toHaveBeenCalledOnce();
  expect(sendButton()).toHaveAttribute("aria-disabled", "true");
  finish();
  await vi.waitFor(() => expect(sendButton()).toHaveAttribute("aria-disabled", "false"));
});

it("can send again after an error, which is then forgotten", async () => {
  const action = vi
    .fn<() => Promise<void>>()
    .mockRejectedValueOnce(new Error("No answer"))
    .mockResolvedValueOnce();
  render(<SendButton action={action} />);

  fireEvent.click(sendButton());
  expect(await screen.findByText("No answer")).toBeInTheDocument();
  expect(sendButton()).toHaveAttribute("aria-disabled", "false");

  fireEvent.click(sendButton());
  expect(screen.queryByText("No answer")).not.toBeInTheDocument();
  await vi.waitFor(() => expect(sendButton()).toHaveAttribute("aria-disabled", "false"));
  expect(action).toHaveBeenCalledTimes(2);
});

it("passes the value given to submit on to the action", async () => {
  const action = vi.fn<(score: number | null) => Promise<void>>().mockResolvedValue();
  const { result } = renderHook(() => useSubmit(action));

  act(() => result.current.submit(4.5));
  await vi.waitFor(() => expect(result.current.isSending).toBe(false));

  expect(action).toHaveBeenCalledExactlyOnceWith(4.5);
});
