// Logo texte provisoire « ATELIERS MICHEL ».
// À remplacer par le logo officiel (SVG) si l'équipe valide son utilisation :
// le guide présente l'entreprise comme fictive.
type LogoProps = {
  className?: string
  /** Sur fond encre : texte blanc et orange vif (contraste 5,8 sur l'encre) */
  surFonce?: boolean
}

export function Logo({ className = '', surFonce = false }: LogoProps) {
  return (
    <span
      className={`inline-flex items-center gap-2 font-bold tracking-[0.12em] ${surFonce ? 'text-white' : 'text-ink'} ${className}`}
      aria-label="Ateliers Michel"
    >
      <span aria-hidden="true" className="size-3 bg-brand" />
      <span aria-hidden="true">
        ATELIERS <span className={surFonce ? 'text-brand' : 'text-brand-strong'}>MICHEL</span>
      </span>
    </span>
  )
}
