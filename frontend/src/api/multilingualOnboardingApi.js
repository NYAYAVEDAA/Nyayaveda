import api from "./client";

export const multilingualApi = {
  detect: (text) => api.post("/multilingual/detect", { text }).then((r) => r.data),
  translate: (payload) => api.post("/multilingual/translate", payload).then((r) => r.data),
};

export const onboardingApi = {
  submitRequest: (payload) => api.post("/onboarding/request", payload).then((r) => r.data),
  uploadDocument: (onboardingId, file) => {
    const formData = new FormData();
    formData.append("file", file);
    return api
      .post(`/onboarding/${onboardingId}/document`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  getMyRequests: () => api.get("/onboarding/my").then((r) => r.data),
  getSeniorRequests: () => api.get("/onboarding/senior/requests").then((r) => r.data),
  seniorVerifyOtp: (onboardingId, payload) =>
    api.post(`/onboarding/${onboardingId}/senior-verify-otp`, payload).then((r) => r.data),
};
