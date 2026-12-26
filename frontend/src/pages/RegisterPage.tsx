import { useState } from "react";
import { Navigate, useLocation } from "react-router";

import { logIn, register } from "../api/auth";
import { type LoginState, readLoginState } from "../auth/loginState";
import { checkPassword, checkUsername, PASSWORD_RULE, USERNAME_RULE } from "../auth/rules";
import { startSession } from "../auth/session";
import { AuthForm } from "../components/AuthForm";
import { AuthLink } from "../components/AuthLink";
import { ShowPasswordButton } from "../components/ShowPasswordButton";
import { TextField } from "../components/TextField";
import { useSubmit } from "../hooks/useSubmit";

const ERROR_TEXTS = { 409: "This username is already taken" };

/** After the registration, `RequireLogout` opens the page the user came from. */
export function RegisterPage() {
  const { from } = readLoginState(useLocation().state);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [isPasswordVisible, setIsPasswordVisible] = useState(false);
  const [usernameError, setUsernameError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [confirmationError, setConfirmationError] = useState<string | null>(null);
  const [mustLogIn, setMustLogIn] = useState(false);

  /** Show the mistakes under their fields, and tell whether there are none. */
  function checkFields(): boolean {
    const newUsernameError = checkUsername(username);
    const newPasswordError = checkPassword(password);
    const newConfirmationError = password === confirmation ? null : "The passwords do not match";
    setUsernameError(newUsernameError);
    setPasswordError(newPasswordError);
    setConfirmationError(newConfirmationError);
    return newUsernameError === null && newPasswordError === null && newConfirmationError === null;
  }

  const { isSending, error, submit } = useSubmit(async () => {
    if (!checkFields()) return;

    await register({ username, password });
    try {
      const { access_token } = await logIn({ username, password });
      startSession(access_token);
    } catch {
      // The account exists: an error here would make the user register again.
      setMustLogIn(true);
    }
  });

  // Not a `navigate` call after the failed login: it would also move a user who has left the page.
  if (mustLogIn) {
    const state: LoginState = { from, notice: "created" };
    return <Navigate to="/login" replace state={state} />;
  }

  const passwordType = isPasswordVisible ? "text" : "password";
  return (
    <AuthForm
      title="Register"
      error={error}
      errorTexts={ERROR_TEXTS}
      isSending={isSending}
      onSubmit={submit}
      footer={
        <>
          Already have an account?{" "}
          <AuthLink to="/login" className="text-indigo-700 hover:underline">
            Log in
          </AuthLink>
        </>
      }
    >
      <TextField
        label="Username"
        hint={USERNAME_RULE}
        error={usernameError}
        autoComplete="username"
        value={username}
        onChange={(event) => setUsername(event.target.value)}
      />
      <TextField
        label="Password"
        hint={PASSWORD_RULE}
        error={passwordError}
        type={passwordType}
        autoComplete="new-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      <TextField
        label="Confirm password"
        error={confirmationError}
        type={passwordType}
        autoComplete="new-password"
        value={confirmation}
        onChange={(event) => setConfirmation(event.target.value)}
      />
      <ShowPasswordButton
        isVisible={isPasswordVisible}
        onToggle={() => setIsPasswordVisible(!isPasswordVisible)}
      />
    </AuthForm>
  );
}
