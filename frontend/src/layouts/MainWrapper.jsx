import { useEffect, useRef } from 'react';
import { useAuthStore } from '../store/auth';
import { setUser as restoreUserSession } from '../utils/auth';

const MainWrapper = ({ children }) => {
    const restoreStarted = useRef(false);
    const isAuthReady = useAuthStore((state) => state.isAuthReady);

    useEffect(() => {
        if (!restoreStarted.current) {
            restoreStarted.current = true;
            restoreUserSession();
        }
    }, []);

    if (!isAuthReady) {
        return null;
    }

    return children;
};

export default MainWrapper;
