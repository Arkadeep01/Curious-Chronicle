import apiInstance from "./axios";

// Kept for backwards compatibility: all requests use the shared secured client.
const useAxios = () => apiInstance;

export default useAxios;
