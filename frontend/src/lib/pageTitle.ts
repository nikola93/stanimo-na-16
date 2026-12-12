const siteTitle = document.title

export function setPageTitle(title?: string) {
  document.title = title ? `${title} | ${siteTitle}` : siteTitle
}
