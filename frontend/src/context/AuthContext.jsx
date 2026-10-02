import React, { createContext, useContext } from 'react'

/**
 * AuthContext — expõe o usuário autenticado e a ação de logout para toda a
 * árvore do app (depois do AuthGate). Em modo legado (sem DB) o `user` pode ser
 * null e `dbEnabled` false — nesse caso não há logout por senha a oferecer.
 */
const AuthContext = createContext({
  user: null,
  dbEnabled: false,
  logout: async () => {},
})

export function AuthProvider({ value, children }) {
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuthContext() {
  return useContext(AuthContext)
}

export default AuthContext
