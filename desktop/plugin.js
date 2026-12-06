/**
 * System prompt editor for Hermes Desktop and the gateway Webapp.
 * The sentences below are the same ones help_text.py prints. tests/test_help_text.py fails if they differ.
 */

import { useEffect, useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

const OPENING = [
  'Installing and enabling this plugin does not change the system prompt.',
  'The prompt changes only when a preset is selected.',
  'Choosing a preset, or creating one, selects it.'
]
const KEEP_LINE = 'Keep leaves that part of the Hermes prompt as Hermes wrote it.'
const REWRITE_LINE = 'Rewrite replaces that part with the text stored in this preset.'
const DROP_LINE = 'Drop removes that part from the prompt that is sent.'
const RESET_LINE = 'Reset rewrites one preset from its template and leaves every other preset in place.'
const REVERT_LINE = 'Revert deletes every preset on this profile, copies decision-maker back, and selects nothing.'

let rest = null

function line(text) {
  return jsx('p', { style: { margin: '0 0 0.35rem' }, children: text })
}

function Editor() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [picked, setPicked] = useState('')
  const [draft, setDraft] = useState(null)
  const [newName, setNewName] = useState('')
  const [source, setSource] = useState('')
  const [renameTo, setRenameTo] = useState('')

  async function load() {
    const payload = await rest('/state')
    setData(payload)
    const names = Object.keys(payload.presets || {})
    setPicked(current => (current && payload.presets[current] ? current : payload.active || names[0] || ''))
  }

  useEffect(() => {
    if (!rest) {
      setError('This Hermes build has no plugin API bridge. Use hermes system-prompt on the gateway.')
      return
    }
    load().catch(exc => setError(exc && exc.message ? exc.message : 'Could not load prompt policy.'))
  }, [])

  useEffect(() => {
    if (!data || !picked || !data.presets[picked]) {
      setDraft(null)
      return
    }
    setDraft(JSON.parse(JSON.stringify(data.presets[picked])))
  }, [data, picked])

  async function run(body) {
    setBusy(true)
    setError('')
    try {
      const payload = await rest('/state', { method: 'POST', body })
      setData(payload)
      return payload
    } catch (exc) {
      setError(exc && exc.message ? exc.message : 'Could not save.')
      return null
    } finally {
      setBusy(false)
    }
  }

  if (!data) {
    return jsx('div', { children: error || 'Loading prompt policy…' })
  }

  const names = Object.keys(data.presets || {}).sort()
  const template = draft && draft.template ? draft.template : ''
  const sources = [''].concat(data.templates || []).concat(names).filter((value, index, all) => all.indexOf(value) === index)

  function setSection(id, patch) {
    const next = JSON.parse(JSON.stringify(draft))
    next.sections = next.sections || {}
    next.sections[id] = Object.assign({}, next.sections[id] || { action: 'keep' }, patch)
    setDraft(next)
  }

  return jsxs('div', {
    style: { maxWidth: '52rem' },
    children: [
      line('Profile: ' + data.profile),
      line(data.active ? 'Selected: ' + data.active + '. The prompt changes on the next model call.' : 'No preset is selected. The prompt is unchanged.'),
      ...OPENING.map(text => line(text)),
      line(KEEP_LINE),
      line(REWRITE_LINE),
      line(DROP_LINE),
      line(RESET_LINE),
      line(REVERT_LINE),
      error ? line(error) : null,
      jsxs('label', {
        children: [
          'Diagnostics ',
          jsx('input', {
            type: 'checkbox',
            checked: !!data.diagnostics,
            onChange: event => run({ action: 'diagnostics', diagnostics: event.target.checked })
          })
        ]
      }),
      jsxs('label', {
        style: { display: 'block', marginTop: '0.6rem' },
        children: [
          'Preset ',
          jsx('select', {
            value: picked,
            onChange: event => setPicked(event.target.value),
            children: names.map(name => jsx('option', { value: name, children: name + (name === data.active ? ' (selected)' : '') }, name))
          })
        ]
      }),
      jsx('button', { type: 'button', disabled: busy || !picked, onClick: () => run({ action: 'use', name: picked }), children: 'Use' }),
      jsx('button', {
        type: 'button',
        disabled: busy || !picked,
        onClick: () => {
          const extra = picked === data.active ? ' The selection will be cleared and the prompt will be unchanged.' : ''
          if (window.confirm('Delete ' + picked + '?' + extra)) {
            run({ action: 'delete', name: picked }).then(payload => {
              const left = Object.keys((payload && payload.presets) || {})
              setPicked((payload && payload.active) || left[0] || '')
            })
          }
        },
        children: 'Delete'
      }),
      template ? jsx('button', {
        type: 'button',
        disabled: busy,
        onClick: () => {
          if (window.confirm(RESET_LINE + ' This overwrites ' + picked + ' from the ' + template + ' template.')) {
            run({ action: 'reset', name: picked, confirm: true })
          }
        },
        children: 'Reset'
      }) : null,
      jsx('input', { value: renameTo, placeholder: 'New name', onChange: event => setRenameTo(event.target.value) }),
      jsx('button', {
        type: 'button',
        disabled: busy || !picked || !renameTo,
        onClick: async () => {
          const payload = await run({ action: 'rename', name: picked, new_name: renameTo })
          if (payload) {
            setPicked(renameTo)
            setRenameTo('')
          }
        },
        children: 'Rename'
      }),
      jsx('input', { value: newName, placeholder: 'New preset', onChange: event => setNewName(event.target.value) }),
      jsx('select', {
        value: source,
        onChange: event => setSource(event.target.value),
        children: sources.map(value => jsx('option', { value, children: value || '(blank)' }, value || 'blank'))
      }),
      jsx('button', {
        type: 'button',
        disabled: busy || !newName,
        onClick: async () => {
          const payload = await run({ action: 'create', name: newName, source })
          if (payload) {
            setPicked(newName)
            setNewName('')
          }
        },
        children: 'Create and select'
      }),
      ...(data.templates || []).map(name => jsx('button', {
        type: 'button',
        disabled: busy,
        onClick: () => {
          if (window.confirm('Restore copies the ' + name + ' template. It does not select it and does not change other presets.')) {
            run({ action: 'restore', name, confirm: true })
          }
        },
        children: 'Restore ' + name
      }, name)),
      jsx('button', {
        type: 'button',
        disabled: busy,
        onClick: () => {
          if (window.confirm(REVERT_LINE + ' Profile: ' + data.profile + '.')) {
            run({ action: 'revert', confirm: true }).then(() => setPicked('decision-maker'))
          }
        },
        children: 'Revert profile'
      }),
      draft ? jsxs('div', {
        children: [
          jsx('h2', { children: 'Edit ' + picked }),
          ...(data.sections || []).map(id => {
            const spec = (draft.sections && draft.sections[id]) || { action: 'keep' }
            const hints = { keep: KEEP_LINE, rewrite: REWRITE_LINE, drop: DROP_LINE }
            return jsxs('div', {
              children: [
                jsxs('label', {
                  children: [
                    id + ' ',
                    jsx('select', {
                      value: spec.action || 'keep',
                      onChange: event => setSection(id, { action: event.target.value }),
                      children: ['keep', 'rewrite', 'drop'].map(value => jsx('option', { value, children: value }, value))
                    })
                  ]
                }),
                line(hints[spec.action || 'keep']),
                spec.action === 'rewrite' && id === 'execution_discipline'
                  ? Object.keys(spec.tags || {}).map(tag => jsx('textarea', {
                    rows: 6,
                    value: spec.tags[tag],
                    onChange: event => {
                      const tags = Object.assign({}, spec.tags)
                      tags[tag] = event.target.value
                      setSection(id, { action: 'rewrite', tags })
                    }
                  }, tag))
                  : null,
                spec.action === 'rewrite' && id !== 'execution_discipline'
                  ? jsx('textarea', {
                    rows: 5,
                    value: spec.text || '',
                    onChange: event => setSection(id, { action: 'rewrite', text: event.target.value })
                  })
                  : null
              ]
            }, id)
          }),
          jsx('textarea', {
            rows: 8,
            value: draft.policy || '',
            onChange: event => {
              const next = JSON.parse(JSON.stringify(draft))
              next.policy = event.target.value
              setDraft(next)
            }
          }),
          jsx('button', {
            type: 'button',
            disabled: busy,
            onClick: () => run({ action: 'save', name: picked, document: draft }),
            children: 'Save'
          })
        ]
      }) : null
    ]
  })
}

export default {
  id: 'hermes-system-prompt',
  name: 'Hermes System Prompt',
  register(ctx) {
    rest = typeof ctx.rest === 'function' ? ctx.rest.bind(ctx) : null
    const page = {
      id: 'settings',
      title: 'System prompt',
      icon: 'notebook',
      render: () => jsx(Editor, {})
    }
    if (typeof ctx.registerSettingsPage === 'function') {
      ctx.registerSettingsPage(page)
      return
    }
    if (typeof ctx.register === 'function') {
      ctx.register({
        area: 'settings.plugins',
        id: 'settings',
        title: 'System prompt',
        render: page.render,
        data: { icon: 'notebook' }
      })
    }
  }
}
