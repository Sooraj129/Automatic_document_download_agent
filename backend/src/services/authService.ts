import jwt from "jsonwebtoken";
import { AppSettings } from "../config/AppSettings";

export interface AuthPayload {
  sub: string;
  role: "admin";
}

export function login(username: string, password: string): string {
  if (
    username !== AppSettings.admin.username ||
    password !== AppSettings.admin.password
  ) {
    throw new Error("Invalid credentials");
  }
  const payload: AuthPayload = { sub: username, role: "admin" };
  return jwt.sign(payload, AppSettings.jwt.secret, {
    expiresIn: AppSettings.jwt.expiresIn as jwt.SignOptions["expiresIn"],
  });
}

export function verify(token: string): AuthPayload {
  return jwt.verify(token, AppSettings.jwt.secret) as AuthPayload;
}
