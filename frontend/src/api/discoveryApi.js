import api from "./client";

export const discoveryApi = {
  matchLawyers: (payload) => api.post("/discovery/match", payload).then((r) => r.data),
};
