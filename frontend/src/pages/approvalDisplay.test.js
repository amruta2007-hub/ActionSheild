import test from 'node:test'
import assert from 'node:assert/strict'
import { getOriginalInstruction, getRecipientLabel } from './approvalDisplay.js'

test('returns the original redacted instruction', () => {
  assert.equal(
    getOriginalInstruction({ original_instruction: 'Send the public status report' }),
    'Send the public status report',
  )
})

test('uses the backward-compatible unavailable fallback', () => {
  assert.equal(
    getOriginalInstruction({}),
    'Original instruction unavailable',
  )
})

test('formats string and object recipients', () => {
  assert.equal(getRecipientLabel('analyst@company.example'), 'analyst@company.example')
  assert.equal(getRecipientLabel({ email: 'person@example.com' }), 'person@example.com')
  assert.equal(getRecipientLabel(null), null)
})
