import api from "./client";

export const lawyerApi = {
  getMyProfile: () => api.get("/lawyers/profile/me").then((r) => r.data),
  upsertProfile: (payload) => api.put("/lawyers/profile", payload).then((r) => r.data),
  uploadDocument: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return api
      .post("/lawyers/profile/document", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  listVerified: (params) => api.get("/lawyers/verified", { params }).then((r) => r.data),
};
