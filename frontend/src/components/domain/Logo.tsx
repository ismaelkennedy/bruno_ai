// Logo texte provisoire « ATELIERS MICHEL ».
// À remplacer par le logo officiel (SVG) si l'équipe valide son utilisation :
// le guide présente l'entreprise comme fictive.
type LogoProps = {
  className?: string
}

export function Logo({ className = '' }: LogoProps) {
  return (
    <span
      className={`inline-flex items-center gap-2 font-bold tracking-[0.12em] text-ink ${className}`}
      aria-label="Ateliers Michel"
    >
      <span aria-hidden="true" className="size-3 bg-brand" />
      <span aria-hidden="true">
        ATELIERS <span className="text-brand-strong">MICHEL</span>
      </span>
    </span>
  )
}
