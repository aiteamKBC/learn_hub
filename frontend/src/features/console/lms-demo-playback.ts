import { createContext, useContext } from 'react'

export const DemoPlaybackContext = createContext<{ start: () => void; pause: () => void } | null>(null)
export const useDemoPlayback = () => useContext(DemoPlaybackContext)
