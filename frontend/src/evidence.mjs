export function insertEvidence(description, extracted) {
  const text = extracted.trim()
  const draft = description.trimEnd()
  if (!text) return { error: 'No readable text. Enter a description manually.' }
  const index = draft.indexOf(text)
  if (index >= 0) return { value: description, start: index }
  const prefix = draft ? draft + '\n' : ''
  if (prefix.length + text.length > 8000) {
    return {
      error:
        'This would exceed 8,000 characters. Copy just the relevant lines into the description.',
    }
  }
  return { value: prefix + text, start: prefix.length }
}
