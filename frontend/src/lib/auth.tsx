"use client";

import React, { createContext, useContext, useState, ReactNode } from "react";
import { LoginResponse, getCurrentUser, logout as apiLogout } from "./api";
import { isAdminRole } from "./hrms-domain";

interface AuthContextType {
    user: LoginResponse | null;
    setUser: (user: LoginResponse | null) => void;
    isAdmin: boolean;
    logout: () => void;
}

const AuthContext = createContext<AuthContextType>({
    user: null,
    setUser: () => { },
    isAdmin: false,
    logout: () => { },
});

export function AuthProvider({ children }: { children: ReactNode }) {
    const [user, setUser] = useState<LoginResponse | null>(() => getCurrentUser());

    const logout = () => {
        apiLogout();
        setUser(null);
    };

    return (
        <AuthContext.Provider
            value={{
                user,
                setUser,
                isAdmin: isAdminRole(user?.role),
                logout,
            }}
        >
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth() {
    return useContext(AuthContext);
}
