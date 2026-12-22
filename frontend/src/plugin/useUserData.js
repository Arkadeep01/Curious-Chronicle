import { useAuthStore } from "../store/auth";

function useUserData() {
  return useAuthStore((state) => state.user);
}

export default useUserData;
