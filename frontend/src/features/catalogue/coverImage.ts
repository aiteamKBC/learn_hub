/** Smaller renditions retain the complete artwork and leave the stored original intact. */
export function coverImage(url: string) {
  if (!/^\/api\/v1\/catalog\/images\/[\w-]+$/.test(url)) return { src: url }
  return {
    src: `${url}?width=640`,
    srcSet: [320, 640, 960, 1920].map(width => `${url}?width=${width} ${width}w`).join(', '),
    sizes: '(min-width: 1500px) 520px, (min-width: 1024px) 400px, (min-width: 640px) 50vw, 100vw',
  }
}
