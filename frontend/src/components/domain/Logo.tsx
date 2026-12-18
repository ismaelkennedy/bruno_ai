// Logo texte provisoire « Ateliers Michel ».
// À remplacer par le logo officiel (SVG) si l'équipe valide son utilisation :
// le guide présente l'entreprise comme fictive.
type LogoProps = {
  className?: string
}

export function Logo({ className = '' }: LogoProps) {
  return (
    <span className={`inline-flex items-center gap-3 ${className}`} aria-label="Ateliers Michel">
      <span
        aria-hidden="true"
        className="inline-flex size-9 items-center justify-center rounded-sm bg-linear-to-br from-[#ff9a3d] to-brand text-sm font-bold text-ink shadow-[0_4px_12px_rgb(242_124_0/0.3)]"
      >
        AM
      </span>
      <span aria-hidden="true" className="leading-tight">
        <span className="block font-semibold text-ink">Ateliers Michel</span>
        <span className="block text-xs text-muted">Copilote de Bruno</span>
      </span>
    </span>
  )
}
