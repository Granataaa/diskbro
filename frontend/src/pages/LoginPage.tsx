import { useState } from "react";
import { useLocation } from "react-router";

import { logIn } from "../api/auth";
import { readLoginState } from "../auth/loginState";
import { startSession } from "../auth/session";
import { AuthForm } from "../components/AuthForm";
import { AuthLink } from "../components/AuthLink";
import { ShowPasswordButton } from "../components/ShowPasswordButton";
import { TextField } from "../components/TextField";
import { useSubmit } from "../hooks/useSubmit";

const NOTICES = {
  expired: "Your session has expired, please log in again",
  created: "Account created, please log in",
};

const ERROR_TEXTS = {
  401: "Wrong username or password",
  429: "Too many failed logins, please try again in a few minutes",
};

/** After the login, `RequireLogout` opens the page the user came from. */
export function LoginPage() {
  const { notice } = readLoginState(useLocation().state);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [isPasswordVisible, setIsPasswordVisible] = useState(false);
  const { isSending, error, submit } = useSubmit(async () => {
    const { access_token } = await logIn({ username, password });
    startSession(access_token);
  });

  return (
    <AuthForm
      title="Log in"
      notice={notice && NOTICES[notice]}
      error={error}
      errorTexts={ERROR_TEXTS}
      isSending={isSending}
      onSubmit={submit}
      footer={
        <>
          No account yet?{" "}
          <AuthLink to="/register" className="text-indigo-700 hover:underline">
            Register
          </AuthLink>
        </>
      }
    >
      <TextField
        label="Username"
        autoComplete="username"
        value={username}
        onChange={(event) => setUsername(event.target.value)}
      />
      <TextField
        label="Password"
        type={isPasswordVisible ? "text" : "password"}
        autoComplete="current-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      <ShowPasswordButton
        isVisible={isPasswordVisible}
        onToggle={() => setIsPasswordVisible(!isPasswordVisible)}
      />
    </AuthForm>
  );
}
