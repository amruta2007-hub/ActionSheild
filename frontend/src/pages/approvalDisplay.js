export function getOriginalInstruction(approval) {
  const instruction = approval?.original_instruction
  return typeof instruction === 'string' && instruction.trim()
    ? instruction
    : 'Original instruction unavailable'
}

export function getRecipientLabel(recipient) {
  if (!recipient) return null
  if (typeof recipient === 'string') return recipient
  return recipient.email || recipient.address || recipient.recipient || null
}
