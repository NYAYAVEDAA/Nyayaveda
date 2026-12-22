import { afterEach, expect, it, vi } from "vitest";
import axios from "axios";
import api from "../src/api/client";

const unauthorized = config => Promise.reject({ config, response: { status: 401 } });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it("shares refresh across simultaneous profile calls and retries each once", async () => {
  vi.stubGlobal("document", { cookie: "nyaya_csrf_token=test" });
  const post = vi.spyOn(axios, "post").mockResolvedValue({});
  const adapter = vi.fn(config => config._retry ? Promise.resolve({ data: 1, config }) : unauthorized(config));
  await Promise.all([api.get("/auth/me", {adapter}), api.get("/auth/me", {adapter})]);
  expect(post).toHaveBeenCalledTimes(1);
  expect(adapter).toHaveBeenCalledTimes(4);
});

it("does not retry bad login credentials", async () => {
  vi.stubGlobal("document", { cookie: "nyaya_csrf_token=test" });
  const post = vi.spyOn(axios, "post").mockResolvedValue({});
  await expect(api.post("/auth/login", {}, {adapter: unauthorized})).rejects.toBeDefined();
  expect(post).not.toHaveBeenCalled();
});

it("stops after one failed retry", async () => {
  vi.stubGlobal("document", { cookie: "nyaya_csrf_token=test" });
  const post = vi.spyOn(axios, "post").mockResolvedValue({});
  await expect(api.get("/auth/me", {adapter: unauthorized})).rejects.toBeDefined();
  expect(post).toHaveBeenCalledTimes(1);
});
