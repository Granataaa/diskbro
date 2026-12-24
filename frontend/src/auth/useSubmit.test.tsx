import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { useSubmit } from "./useSubmit";

function SendButton({ action }: { action: () => Promise<void> }) {
  const { isSending, error, submit } = useSubmit(action);
  return (
    <>
      <button type="button" disabled={isSending} onClick={submit}>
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

  // In one `act`, because each `fireEvent.click` would disable the button before the next one.
  act(() => {
    sendButton().click();
    sendButton().click();
  });

  expect(action).toHaveBeenCalledOnce();
  expect(sendButton()).toBeDisabled();
  finish();
  await vi.waitFor(() => expect(sendButton()).toBeEnabled());
});

it("can send again after an error, which is then forgotten", async () => {
  const action = vi
    .fn<() => Promise<void>>()
    .mockRejectedValueOnce(new Error("No answer"))
    .mockResolvedValueOnce();
  render(<SendButton action={action} />);

  fireEvent.click(sendButton());
  expect(await screen.findByText("No answer")).toBeInTheDocument();
  expect(sendButton()).toBeEnabled();

  fireEvent.click(sendButton());
  expect(screen.queryByText("No answer")).not.toBeInTheDocument();
  await vi.waitFor(() => expect(sendButton()).toBeEnabled());
  expect(action).toHaveBeenCalledTimes(2);
});
