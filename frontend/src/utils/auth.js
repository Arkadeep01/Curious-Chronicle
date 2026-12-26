import { useAuthStore } from "../store/auth";
import authClient from "./authClient";
import jwt_decode from "jwt-decode";
import Cookies from "js-cookie";
import Swal from "sweetalert2";

const LEGACY_ACCESS_TOKEN_COOKIE = "access_token";
const LEGACY_REFRESH_TOKEN_COOKIE = "refresh_token";
const LEGACY_STORE_KEY = "auth-storage";
const SESSION_HINT_KEY = "cc_has_session";

const Toast = Swal.mixin({
    toast: true,
    position: "top",
    showConfirmButton: false,
    timer: 1500,
    timerProgressBar: true,
});

export const isNetworkError = (error) =>
    !error?.response && (!!error?.request || error?.code === "ERR_NETWORK" || error?.message === "Network Error");

let lastNetworkToastAt = 0;
export const notifyNetworkError = () => {
    const now = Date.now();
    if (now - lastNetworkToastAt < 10000) return;
    lastNetworkToastAt = now;
    Toast.fire({
        icon: "warning",
        title: "Cannot reach server. Check that the backend is running.",
    });
};

export const hasSessionHint = () => {
    if (typeof localStorage === "undefined") return false;
    return localStorage.getItem(SESSION_HINT_KEY) === "1";
};

export const markSessionHint = () => {
    if (typeof localStorage !== "undefined") {
        localStorage.setItem(SESSION_HINT_KEY, "1");
    }
};

export const clearSessionHint = () => {
    if (typeof localStorage !== "undefined") {
        localStorage.removeItem(SESSION_HINT_KEY);
    }
};

/** Remove tokens left by older builds in JS-readable cookies/localStorage. */
export const clearLegacyAuthStorage = () => {
    if (typeof document !== "undefined") {
        Cookies.remove(LEGACY_ACCESS_TOKEN_COOKIE, { path: "/" });
        Cookies.remove(LEGACY_REFRESH_TOKEN_COOKIE, { path: "/" });
    }
    if (typeof localStorage !== "undefined") {
        localStorage.removeItem(LEGACY_STORE_KEY);
    }
};

clearLegacyAuthStorage();

export const clearAuthSession = ({ keepSessionHint = false } = {}) => {
    useAuthStore.getState().logout();
    clearLegacyAuthStorage();
    if (!keepSessionHint) {
        clearSessionHint();
    }
};

export const setAuthUser = (access_token) => {
    if (!access_token) {
        clearAuthSession();
        return;
    }
    try {
        const user = jwt_decode(access_token) ?? null;
        if (!user) throw new Error("Invalid access token");
        useAuthStore.getState().setAuth(access_token, user);
        markSessionHint();
    } catch {
        clearAuthSession();
    }
};

export const login = async (email, password) => {
    try {
        const { data, status } = await authClient.post(
            "user/token/",
            { email, password },
            { withCredentials: true }
        );

        if (status === 200 && data?.access) {
            setAuthUser(data.access);
            Toast.fire({
                icon: "success",
                title: "Signed in successfully",
            });
        }

        return { data, error: null };
    } catch (error) {
        if (isNetworkError(error)) {
            notifyNetworkError();
            return { data: null, error: "Cannot reach server. Is the backend running?" };
        }
        return {
            data: null,
            error: error.response?.data?.detail || "Something went wrong",
        };
    }
};

export const register = async (full_name, email, password, password2) => {
    try {
        const { data } = await authClient.post("user/register/", {
            full_name,
            email,
            password,
            password2,
        });

        const loginResult = await login(email, password);
        if (loginResult.error) {
            return { data: null, error: { message: loginResult.error } };
        }

        Toast.fire({
            icon: "success",
            title: "Signed Up Successfully",
        });

        return { data, error: null };
    } catch (error) {
        if (isNetworkError(error)) {
            notifyNetworkError();
            return { data: null, error: { message: "Cannot reach server. Is the backend running?" } };
        }
        return {
            data: null,
            error: error.response?.data || { message: "Something went wrong" },
        };
    }
};

export const logout = async () => {
    try {
        await authClient.post("user/logout/", {}, { withCredentials: true });
    } catch (error) {
        console.error("Logout request failed:", error);
    } finally {
        clearAuthSession();
        Toast.fire({
            icon: "success",
            title: "You have been logged out.",
        });
    }
};

/** Restore the in-memory access token from the HttpOnly refresh cookie. */
export const setUser = async () => {
    try {
        // The refresh token is HttpOnly (not readable by JS). Use a non-sensitive
        // local hint so anonymous visitors do not trigger refresh 400/401 noise.
        if (!hasSessionHint()) {
            clearAuthSession();
            return false;
        }

        const response = await getRefreshToken();
        if (!response?.access) {
            throw new Error("No access token returned");
        }
        setAuthUser(response.access);
        return true;
    } catch (error) {
        const status = error?.response?.status;
        const invalidSession = status === 401 || status === 400 || status === 403;

        if (invalidSession) {
            // Expired/missing/blacklisted/invalid refresh token: clear local session.
            clearAuthSession();
            return false;
        }

        // Temporary backend outage/network issue: preserve session hint so a later
        // reload can restore the session when backend is available again.
        if (isNetworkError(error) || !status || status >= 500) {
            console.warn("Session restore skipped: backend unreachable.");
            notifyNetworkError();
            clearAuthSession({ keepSessionHint: true });
            return false;
        }

        console.error("Error restoring session:", error);
        clearAuthSession();
        return false;
    } finally {
        useAuthStore.getState().setAuthReady(true);
    }
};

export async function getRefreshToken() {
    const response = await authClient.post(
        "user/token/refresh/",
        {},
        { withCredentials: true }
    );
    return response.data;
}

export const isAccessTokenExpired = (accessToken) => {
    try {
        if (!accessToken) return true;
        const decodedToken = jwt_decode(accessToken);
        return decodedToken.exp < Date.now() / 1000;
    } catch {
        return true;
    }
};
