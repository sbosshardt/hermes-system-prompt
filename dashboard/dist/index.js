(function () {
  "use strict";

  var SDK = window.__HERMES_PLUGIN_SDK__;
  var React = SDK.React;
  var useState = SDK.hooks.useState;
  var useEffect = SDK.hooks.useEffect;
  var h = React.createElement;
  var API = "/api/plugins/hermes-system-prompt/state";

  function text(className, value) {
    return h("p", { className: className, style: { margin: "0 0 0.4rem" } }, value);
  }

  function field(label, child) {
    return h("label", { style: { display: "block", margin: "0.6rem 0" } },
      h("span", { style: { display: "block", fontSize: "0.8rem", marginBottom: "0.2rem" } }, label),
      child);
  }

  function button(label, onClick, disabled) {
    return h("button", {
      type: "button",
      disabled: !!disabled,
      onClick: onClick,
      style: { marginRight: "0.4rem", marginBottom: "0.4rem" }
    }, label);
  }

  function SystemPromptPage() {
    var state = useState(null);
    var data = state[0];
    var setData = state[1];
    var errState = useState("");
    var error = errState[0];
    var setError = errState[1];
    var busyState = useState(false);
    var busy = busyState[0];
    var setBusy = busyState[1];
    var nameState = useState("");
    var picked = nameState[0];
    var setPicked = nameState[1];
    var draftState = useState(null);
    var draft = draftState[0];
    var setDraft = draftState[1];
    var newNameState = useState("");
    var newName = newNameState[0];
    var setNewName = newNameState[1];
    var fromState = useState("");
    var fromSource = fromState[0];
    var setFromSource = fromState[1];
    var renameState = useState("");
    var renameTo = renameState[0];
    var setRenameTo = renameState[1];

    function load() {
      return SDK.fetchJSON(API).then(function (payload) {
        setData(payload);
        setError("");
        var names = Object.keys(payload.presets || {});
        var next = payload.active && payload.presets[payload.active] ? payload.active : (names[0] || "");
        setPicked(function (current) {
          return current && payload.presets[current] ? current : next;
        });
        return payload;
      }).catch(function (exc) {
        setError(exc && exc.message ? exc.message : "Could not load prompt policy.");
      });
    }

    useEffect(function () { load(); }, []);

    useEffect(function () {
      if (!data || !picked || !data.presets[picked]) {
        setDraft(null);
        return;
      }
      setDraft(JSON.parse(JSON.stringify(data.presets[picked])));
    }, [data, picked]);

    function run(body) {
      setBusy(true);
      setError("");
      return SDK.fetchJSON(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      }).then(function (payload) {
        setData(payload);
        setBusy(false);
        return payload;
      }).catch(function (exc) {
        setBusy(false);
        setError(exc && exc.message ? exc.message : "Could not save.");
      });
    }

    if (!data) {
      return h("div", { style: { padding: "1rem" } }, error || "Loading prompt policy…");
    }

    var help = data.help || {};
    var names = Object.keys(data.presets || {}).sort();
    var selected = data.active ? data.active : "(none)";
    var preset = draft;
    var template = preset && preset.template ? preset.template : "";

    function setSection(id, patch) {
      var next = JSON.parse(JSON.stringify(preset));
      next.sections = next.sections || {};
      next.sections[id] = Object.assign({}, next.sections[id] || { action: "keep" }, patch);
      setDraft(next);
    }

    function sectionEditor(id) {
      var spec = (preset.sections && preset.sections[id]) || { action: "keep" };
      var hints = { keep: help.keep, rewrite: help.rewrite, drop: help.drop };
      var action = h("select", {
        value: spec.action || "keep",
        onChange: function (event) { setSection(id, { action: event.target.value }); }
      }, ["keep", "rewrite", "drop"].map(function (value) {
        return h("option", { key: value, value: value }, value);
      }));
      var extra = null;
      if (spec.action === "rewrite" && id === "execution_discipline") {
        var tags = spec.tags || {};
        extra = h("div", null, Object.keys(tags).map(function (tag) {
          return field(tag, h("textarea", {
            key: tag,
            rows: 6,
            value: tags[tag],
            style: { width: "100%" },
            onChange: function (event) {
              var nextTags = Object.assign({}, tags);
              nextTags[tag] = event.target.value;
              setSection(id, { tags: nextTags, action: "rewrite" });
            }
          }));
        }));
      } else if (spec.action === "rewrite") {
        extra = field("Replacement", h("textarea", {
          rows: 5,
          value: spec.text || "",
          style: { width: "100%" },
          onChange: function (event) { setSection(id, { text: event.target.value, action: "rewrite" }); }
        }));
      }
      return h("div", { key: id, style: { marginBottom: "0.8rem" } },
        field(id, action),
        text(null, hints[spec.action || "keep"] || ""),
        extra);
    }

    return h("div", { style: { padding: "1rem", maxWidth: "52rem" } },
      h("h1", { style: { fontSize: "1.25rem", marginTop: 0 } }, "System prompt"),
      text(null, "Profile: " + data.profile),
      text(null, data.active
        ? "Selected: " + selected + ". The prompt changes on the next model call."
        : "No preset is selected. The prompt is unchanged."),
      (help.opening || []).map(function (line) { return text(null, line); }),
      text(null, help.keep),
      text(null, help.rewrite),
      text(null, help.drop),
      text(null, help.reset),
      text(null, help.revert),
      error ? text(null, error) : null,
      field("Diagnostics", h("input", {
        type: "checkbox",
        checked: !!data.diagnostics,
        onChange: function (event) { run({ action: "diagnostics", diagnostics: event.target.checked }); }
      })),
      field("Preset", h("select", {
        value: picked,
        onChange: function (event) { setPicked(event.target.value); }
      }, names.map(function (name) {
        return h("option", { key: name, value: name }, name + (name === data.active ? " (selected)" : ""));
      }))),
      h("div", null,
        button("Use", function () { run({ action: "use", name: picked }); }, busy || !picked),
        button("Delete", function () {
          if (window.confirm("Delete " + picked + "?" + (picked === data.active ? " The selection will be cleared and the prompt will be unchanged." : ""))) {
            run({ action: "delete", name: picked }).then(function (payload) {
              var left = Object.keys((payload && payload.presets) || {});
              setPicked((payload && payload.active) || left[0] || "");
            });
          }
        }, busy || !picked),
        template ? button("Reset", function () {
          if (window.confirm(help.reset + " This overwrites " + picked + " from the " + template + " template.")) {
            run({ action: "reset", name: picked, confirm: true });
          }
        }, busy) : null
      ),
      field("Rename to", h("input", {
        value: renameTo,
        onChange: function (event) { setRenameTo(event.target.value); }
      })),
      button("Rename", function () {
        run({ action: "rename", name: picked, new_name: renameTo }).then(function () {
          setPicked(renameTo);
          setRenameTo("");
        });
      }, busy || !picked || !renameTo),
      field("New preset name", h("input", {
        value: newName,
        onChange: function (event) { setNewName(event.target.value); }
      })),
      field("Copy from", h("select", {
        value: fromSource,
        onChange: function (event) { setFromSource(event.target.value); }
      }, [""].concat(data.templates || []).concat(names).filter(function (value, index, all) {
        return all.indexOf(value) === index;
      }).map(function (value) {
        return h("option", { key: value || "blank", value: value }, value || "(blank)");
      }))),
      button("Create and select", function () {
        run({ action: "create", name: newName, source: fromSource }).then(function () {
          setPicked(newName);
          setNewName("");
        });
      }, busy || !newName),
      h("div", { style: { marginTop: "0.6rem" } },
        (data.templates || []).map(function (name) {
          return button("Restore " + name, function () {
            if (window.confirm("Restore copies the " + name + " template. It does not select it and does not change other presets.")) {
              run({ action: "restore", name: name, confirm: true });
            }
          }, busy);
        }),
        button("Revert profile", function () {
          if (window.confirm(help.revert + " Profile: " + data.profile + ".")) {
            run({ action: "revert", confirm: true }).then(function () { setPicked("decision-maker"); });
          }
        }, busy)
      ),
      preset ? h("div", { style: { marginTop: "1rem" } },
        h("h2", { style: { fontSize: "1rem" } }, "Edit " + picked),
        (data.sections || []).map(sectionEditor),
        field("Policy", h("textarea", {
          rows: 8,
          value: preset.policy || "",
          style: { width: "100%" },
          onChange: function (event) {
            var next = JSON.parse(JSON.stringify(preset));
            next.policy = event.target.value;
            setDraft(next);
          }
        })),
        field("Edits (JSON list)", h("textarea", {
          rows: 4,
          value: JSON.stringify(preset.edits || [], null, 2),
          style: { width: "100%" },
          onChange: function (event) {
            try {
              var parsed = JSON.parse(event.target.value || "[]");
              var next = JSON.parse(JSON.stringify(preset));
              next.edits = parsed;
              setDraft(next);
              setError("");
            } catch (exc) {
              setError("Edits must be JSON.");
            }
          }
        })),
        button("Save", function () { run({ action: "save", name: picked, document: preset }); }, busy)
      ) : null
    );
  }

  window.__HERMES_PLUGINS__.register("hermes-system-prompt", SystemPromptPage);
})();
