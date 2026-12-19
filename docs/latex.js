/* Leanify readable mathematics v0.4.2: presentation only, not a verified translation.
 * The formal Lean statement and kernel-checked proof remain authoritative.
 * No executable Lean, arbitrary HTML, or user-supplied LaTeX is evaluated here.
 */
(function (global) {
  'use strict';
  function region(source, name) {
    const begin = '-- LEANIFY_' + name + '_BEGIN';
    const end = '-- LEANIFY_' + name + '_END';
    const i = (source || '').indexOf(begin);
    const j = (source || '').indexOf(end, i + begin.length);
    return i >= 0 && j >= 0 ? source.slice(i + begin.length, j).trim() : '';
  }
  const TEX_SPECIAL = {'\\': '\\textbackslash{}', '{': '\\{', '}': '\\}', '%':'\\%', '&':'\\&', '#':'\\#', '_':'\\_', '$':'\\$', '^':'\\textasciicircum{}', '~':'\\textasciitilde{}'};
  function escapeTex(value) { return [...String(value ?? '')].map(c => TEX_SPECIAL[c] || c).join(''); }
  function mathText(value) { return '\\text{' + escapeTex(value) + '}'; }
  const SYMBOLS = {
    'ℕ':'\\mathbb{N}', 'ℤ':'\\mathbb{Z}', 'ℚ':'\\mathbb{Q}', 'ℝ':'\\mathbb{R}', 'ℂ':'\\mathbb{C}',
    '𝕜':'\\mathbb{K}', 'α':'\\alpha', 'β':'\\beta', 'γ':'\\gamma', 'δ':'\\delta',
    'ε':'\\varepsilon', 'θ':'\\theta', 'λ':'\\lambda', 'μ':'\\mu', 'ν':'\\nu',
    'ρ':'\\rho', 'σ':'\\sigma', 'τ':'\\tau', 'φ':'\\varphi', 'ψ':'\\psi',
    'ω':'\\omega', 'π':'\\pi', 'Γ':'\\Gamma', 'Δ':'\\Delta', 'Σ':'\\Sigma',
    '≤':'\\leq', '≥':'\\geq', '≠':'\\neq', '∈':'\\in', '∉':'\\notin',
    '⊆':'\\subseteq', '⊂':'\\subset', '∩':'\\cap', '∪':'\\cup', '∅':'\\varnothing',
    '∧':'\\land', '∨':'\\lor', '¬':'\\neg', '∀':'\\forall', '∃':'\\exists',
    '↔':'\\iff', '→':'\\rightarrow', '↦':'\\mapsto', '⇒':'\\Longrightarrow',
    '⟹':'\\Longrightarrow', '×':'\\times', '∙':'\\cdot', '⬝':'\\cdot',
    '⋅':'\\cdot', '∘':'\\circ', '⊕':'\\oplus', '⊗':'\\otimes', '⊥':'\\perp',
    '⊤':'\\top', '∑':'\\sum', '∏':'\\prod', '⋂':'\\bigcap', '⋃':'\\bigcup',
    '≃':'\\simeq', '≅':'\\cong', '∥':'\\parallel', '⋆':'\\star'
  };
  const TOKENIZER = /[\p{L}\p{M}_][\p{L}\p{M}\p{N}_'₀-₉]*(?:\.[\p{L}\p{M}\p{N}_']+)*|[0-9]+|→|↔|⇒|⟹|≤|≥|≠|∈|∉|⊆|⊂|∩|∪|∧|∨|¬|∀|∃|∑|∏|⋂|⋃|\|\||:=|=>|[^\s]/gu;
  function ident(name) {
    if (SYMBOLS[name]) return SYMBOLS[name];
    if (/^\d+$/.test(name)) return name;
    if (name === 'True') return '\\mathrm{True}';
    if (name === 'False') return '\\mathrm{False}';
    if (name === 'Nat') return '\\mathbb{N}';
    if (name === 'Int') return '\\mathbb{Z}';
    if (name === 'Real') return '\\mathbb{R}';
    if (name === 'Complex') return '\\mathbb{C}';
    if (name === 'Set') return '\\mathcal{P}';
    if (name === 'Finset') return '\\mathrm{Finset}';
    if (name === 'Fin') return '\\mathrm{Fin}';
    if (name === 'Disjoint') return '\\operatorname{Disjoint}';
    if (name === 'Continuous' || name === 'Differentiable' || name === 'Antitone' || name === 'Injective' || name === 'Surjective' || name === 'Bijective') return '\\operatorname{' + name + '}';
    if (name === 'Nonempty') return '\\operatorname{Nonempty}';
    if (/^EIGENMIN_/.test(name)) return '\\lambda_{\\min}(' + ident(name.slice(9)) + ')';
    if (/^EIGENMAX_/.test(name)) return '\\lambda_{\\max}(' + ident(name.slice(9)) + ')';
    if (/^QFORM_/.test(name)) { const m=/^QFORM_([^_]+)_([^_]+)$/.exec(name); if(m) return '\\operatorname{Re}(' + ident(m[2]) + '^{*}' + ident(m[1]) + ident(m[2]) + ')'; }
    if (name.endsWith('.card')) return '\\lvert ' + ident(name.slice(0,-5)) + ' \\rvert';
    if (name.endsWith('.IsHermitian')) return '\\operatorname{Hermitian}(' + ident(name.split('.')[0]) + ')';
    if (name.endsWith('.IsSymmetric')) return '\\operatorname{Symmetric}(' + ident(name.split('.')[0]) + ')';
    if (name.endsWith('.eigenvalues')) return '\\operatorname{eig}(' + ident(name.split('.')[0].replace(/^h([A-Z])/, '$1')) + ')';
    if (name.endsWith('.re')) return '\\operatorname{Re}(' + ident(name.slice(0,-3)) + ')';
    if (name.endsWith('.im')) return '\\operatorname{Im}(' + ident(name.slice(0,-3)) + ')';
    if (name.length === 1 && /^[A-Za-z]$/.test(name)) return name;
    if (/^[A-Za-z][A-Za-z0-9]*$/.test(name) && name.length <= 2) return name;
    return '\\operatorname{' + escapeTex(name) + '}';
  }
  function mathTokens(s) {
    const tokens = String(s).match(TOKENIZER) || [];
    let normOpen = false;
    const out=[];
    for (let i=0;i<tokens.length;i++) {
      const t=tokens[i];
      if (t === '^' && i+1<tokens.length) {
        const next=tokens[++i];
        if(next === '{') { out.push('^{'); continue; }
        out.push('^{' + (SYMBOLS[next]||ident(next)) + '}');continue;
      }
      if (t === '‖') {out.push(normOpen?'\\rVert':'\\lVert');normOpen=!normOpen;continue;}
      if (t === '|') {out.push(normOpen?'\\rvert':'\\lvert');normOpen=!normOpen;continue;}
      if (t === '*') {out.push('\\cdot');continue;}
      if (t === ':') {out.push('\\mathbin{:}');continue;}
      if (t === '=>') {out.push('\\Rightarrow');continue;}
      if (t === ':=') {out.push('\\mathrel{:=}');continue;}
      if (t === '⟨') {out.push('\\langle');continue;}
      if (t === '⟩') {out.push('\\rangle');continue;}
      if (t === '₀') {out.push('_0');continue;}
      if (t === '#') {out.push('\\#');continue;}
      if (/^[\p{L}\p{M}_\d]/u.test(t)) {out.push(ident(t));continue;}
      if (SYMBOLS[t]) {out.push(SYMBOLS[t]);continue;}
      if (/^[()[\]{}_,.+\-=/<>!]$/.test(t)) {out.push(t);continue;}
      // Arbitrary syntax is visually represented without permitting TeX control sequences.
      out.push(mathText(t));
    }
    return out.join(' ').replace(/\s+([,;.)\]}])/g,'$1').replace(/([([{])\s+/g,'$1 ');
  }
  function simplifyMath(expr) {
    // Targeted rewrites by mathematical construct, not by theorem identifier.
    // Each rewrite is presentation-only; original Lean source is always visible.
    return String(expr || '')
      .replace(/\bFinset\.univ\.inf'\s+Finset\.univ_nonempty\s+(h[A-Za-z0-9_]+)\.eigenvalues/g,
        (_s,h)=>'EIGENMIN_' + h.slice(1))
      .replace(/\bFinset\.univ\.sup'\s+Finset\.univ_nonempty\s+(h[A-Za-z0-9_]+)\.eigenvalues/g,
        (_s,h)=>'EIGENMAX_' + h.slice(1))
      .replace(/\b([A-Za-z_][A-Za-z0-9_]*)\.card\b/g, (_s,n)=>'card(' + n + ')')
      .replace(/\(dotProduct\s+\(star\s+\(([A-Za-z_][A-Za-z0-9_]*)\s*:\s*Fin\s+\w+\s*→\s*ℂ\)\)\s+\(([A-Za-z_][A-Za-z0-9_]*)\.mulVec\s+\(\1\s*:\s*Fin\s+\w+\s*→\s*ℂ\)\)\)\.re/g, (_s,x,a)=>'QFORM_'+a+'_'+x);
  }
  function mathExpression(src) {
    let s=simplifyMath(String(src||'').trim().replace(/--[^\n]*/g,'').replace(/\s+/g,' '));
    if(!s) return mathText('No statement available');
    // Replace common Lean syntax whose meaning can be rendered unambiguously.
    s=s.replace(/\bcard\(([^()]*)\)/g, '|$1|')
      .replace(/∀\s*\(([A-Za-z_][A-Za-z0-9_]*)\s*:\s*EuclideanSpace\s+ℂ\s+\(Fin\s+([A-Za-z_][A-Za-z0-9_]*)\)\)\s*,/g, '∀ $1 ∈ ℂ ^ $2 ,');
    let out=mathTokens(s);
    // Postprocess structural representation for visually clear mathematical notation.
    out=out.replace(/\\lambda\s*\\text\{₀\}/g,'\\lambda_{\\min}')
      .replace(/\\lambda\s*\\text\{₁\}/g,'\\lambda_{\\max}');
    return out;
  }
  function unwrapPair(text,start) {
    const openings={'(':')','{':'}','[':']','⦃':'⦄'};
    const stack=[];
    for(let i=start;i<text.length;i++) {
      let ch=text[i];if(openings[ch]) {stack.push(openings[ch]);continue;}
      if(stack.length && ch===stack[stack.length-1]) {stack.pop();if(!stack.length)return {content:text.slice(start+1,i), end:i+1};}
    }
    return null;
  }
  function colonAtTop(text) {
    const pairs={'(':')','{':'}','[':']','⦃':'⦄'};
    const stack=[];
    for(let i=0;i<text.length;i++) {const c=text[i];if(pairs[c])stack.push(pairs[c]);else if(stack.length&&stack[stack.length-1]===c)stack.pop();else if(!stack.length&&c===':')return i;}
    return -1;
  }
  function theoremParts(statement) {
    const s=String(statement||'').replace(/--[^\n]*/g,'').trim();
    const m=/\b(theorem|lemma|example)\s+([\p{L}\p{N}_']+)/u.exec(s);
    if(!m) return {name:'unnamed', binders:[], conclusion:s, parsed:false};
    const binders=[];let p=m.index+m[0].length;
    while(p<s.length) {
      while(/\s/.test(s[p]||''))p++;
      if('([{⦃'.includes(s[p]||'')&&s[p]) {
        const entry=unwrapPair(s,p);
        if(!entry)break;
        binders.push({raw:entry.content.trim(),kind:s[p]});p=entry.end;
      } else break;
    }
    while(/\s/.test(s[p]||''))p++;
    const body=s[p]===':'?s.slice(p+1):s.slice(p);
    const clean=body.replace(/\s*:=\s*by\b[\s\S]*$/,'').replace(/\s*:=\s*sorry\b[\s\S]*$/,'').trim();
    return {name:m[2],binders, conclusion:clean||s, parsed:!!clean};
  }
  function renderType(src) {
    const t=String(src).trim();
    if(/^Type\s*\*?$/.test(t))return '\\mathsf{Type}';
    if(/^Set\s+(\S+)$/.test(t))return '\\mathcal{P}(' + mathExpression(t.slice(4)) + ')';
    if(/^Finset\s+/.test(t))return '\\mathrm{Finset}(' + mathExpression(t.slice(7)) + ')';
    if(/^Fin\s+/.test(t)) { const m=/^Fin\s+(\w+)\s*→\s*(.*)$/.exec(t);if(m)return '\\mathrm{Fin}('+mathExpression(m[1])+')\\to '+mathExpression(m[2]);return '\\mathrm{Fin}(' + mathExpression(t.slice(4)) + ')'; }
    if(/^EuclideanSpace\s+ℂ\s+\(Fin\s+([^)]+)\)$/.test(t))return '\\mathbb{C}^{' + mathExpression(t.match(/\(Fin\s+([^)]+)\)/)[1]) + '}';
    if(/^Matrix\s+\(Fin\s+([^)]*)\)\s+\(Fin\s+([^)]*)\)\s+ℂ$/.test(t)) {
      const m=t.match(/^Matrix\s+\(Fin\s+([^)]*)\)\s+\(Fin\s+([^)]*)\)\s+ℂ$/);
      return '\\mathbb{C}^{' +mathExpression(m[1])+'\\times '+mathExpression(m[2])+'}';
    }
    return mathExpression(t);
  }
  function renderBinder(binder) {
    const raw=binder.raw, i=colonAtTop(raw);
    if(i<0) {
      if(/^NeZero\s+(.+)$/.test(raw))return {text:'',math:mathExpression(raw.slice(7))+'\\neq 0',hyp:true};
      return {text:'',math:mathExpression(raw),hyp:binder.kind==='['};
    }
    const names=raw.slice(0,i).trim(),type=raw.slice(i+1).trim();
    if (/^(h[A-Za-z0-9_']*|hx|hy|hz)$/.test(names) && !/^Type|Set|Finset|Matrix|ℕ|ℝ|ℂ|ℤ|Fin\b/.test(type))
      return {text:'',math:mathExpression(type),hyp:true};
    const bound=names.split(/\s+/).map(ident).join(',\\;');
    return {text:'',math:bound+'\\in '+renderType(type),hyp:false};
  }
  function renderConclusion(conclusion) {
    const raw=String(conclusion||'').trim();
    // Quantified variables inside the theorem conclusion remain part of the formula.
    return mathExpression(raw);
  }
  function mathCandidate(statement) {
    const p=theoremParts(statement);
    if(!p.parsed) {
      const math=p.conclusion?mathExpression(p.conclusion):mathText('No Lean statement generated yet');
      return {math, parts:[{label:'Formal claim',math}],kind:'fallback',parsed:false};
    }
    const binder=p.binders.map(renderBinder);
    const vars=binder.filter(x=>!x.hyp).map(x=>x.math);
    const hyps=binder.filter(x=>x.hyp).map(x=>x.math);
    const conclusion=renderConclusion(p.conclusion)||mathText('Conclusion unavailable');
    const parts=[];
    if(vars.length) {
      // Keeping independent quantified declarations in separate viewports
      // prevents a single huge display equation from stretching the page.
      vars.forEach((v,i)=>parts.push({label:i===0?'Universally quantified':'Variable declaration',math:'\\forall\\;'+v}));
    }
    if(hyps.length)hyps.forEach(h=>parts.push({label:'Assumption',math:h}));
    parts.push({label:'Conclusion',math:conclusion});
    const pre=[vars.length?'\\forall\\;'+vars.join(',\\;'):'',hyps.length?'\\bigl('+hyps.join('\\land ')+'\\bigr)\\Longrightarrow':''].filter(Boolean).join('\\quad ');
    return {math:(pre?pre+'\\quad ':'')+conclusion,parts,kind:'syntax-derived',parsed:true};
  }
  // Render only self-contained mathematical propositions from the proof; do not
  // turn tactic scripts or giant dependent-type declarations into fake LaTeX.
  function proofSteps(proof) {
    const source=String(proof||'').trim();
    if(!source || /^sorry\s*$/.test(source))return [];
    const steps=[];
    const intro=[...source.matchAll(/^\s*(?:intro|intros)\s+([^\n]+)/gm)];
    if(intro.length)steps.push({text:'Introduce the arbitrary objects and hypotheses required by the theorem.'});
    const head=/^([ \t]*)have\s+([\p{L}\p{N}_']+)\s*:\s*/gmu;
    const claims=[...source.matchAll(head)].slice(0,14);
    for (let k=0;k<claims.length;k++) {
      const m=claims[k];
      const from=m.index+m[0].length;
      const after=source.slice(from);
      // A genuine `have ... := by` can span several lines. Do not cross into
      // another tactic/declaration while looking for its proof delimiter.
      const match=/\s*:=\s*by\b/.exec(after);
      const nextHave=source.indexOf('\n  have ',from);
      const nextIndented=source.slice(from).search(/\n[ \t]*(?:have|let|intro|intros|rw|simp|exact|apply|refine|calc|constructor|omega|linarith|ring)\b/);
      const bound=Math.min(nextHave<0?Infinity:nextHave-from,nextIndented<0?Infinity:nextIndented);
      if(!match || match.index>bound) {
        steps.push({text:'Lean proves an auxiliary result ('+m[2]+'); its full definition can be inspected in the exact formal proof.'});
        continue;
      }
      const claim=after.slice(0,match.index).trim().replace(/\s+/g,' ');
      // Avoid over-long lines and Lean-specific constructs that cannot be
      // faithfully rendered by the generic syntax converter.
      const unsupported=/\b(?:fun|let|have|by|if|then|else|match|with|where|calc|simp|exact|refine|rfl)\b|:=|=>|⟨|⟩|\.(?:image|val|repr|toFinset)\b/.test(claim);
      const tooLong=claim.length>145;
      if(unsupported||tooLong) {
        steps.push({text:'Lean establishes an auxiliary lemma ('+m[2]+'). Its '+(tooLong?'full statement is lengthy and':'statement contains Lean-specific syntax and')+' is available in the exact formal proof.'});
      } else {
        steps.push({text:'Establish the intermediate proposition '+m[2]+':',math:mathExpression(claim)});
      }
    }
    if(/\bconstructor\b/.test(source))steps.push({text:'Prove each component of the stated conclusion separately.'});
    if(/\bFinset\.sum_le_sum\b|\bFinset\.inf'_le\b|\bFinset\.le_sup'\b/.test(source))steps.push({text:'Compare finite sums term by term, using the lower and upper bounds.'});
    if(/\bomega\b/.test(source))steps.push({text:'Finish the discrete arithmetic obligations.'});
    if(/\blinarith\b/.test(source))steps.push({text:'Discharge the resulting linear inequalities.'});
    if(/\bring\b/.test(source))steps.push({text:'Simplify the required polynomial identities.'});
    if(/\bsimp\b/.test(source)&&steps.length<3)steps.push({text:'Lean simplifies the remaining expressions using previously established lemmas.'});
    if(!steps.length)steps.push({text:'The complete argument is in the exact Lean proof. Its tactics cannot safely be converted to a mathematical prose proof automatically.'});
    return steps;
  }
  function documentTex({identifier,informal,statement,proof,preview,steps,verified,verificationText,axioms}) {
    const lines=[
      '% Machine-rendered Lean 4 presentation (NOT a kernel-verified LaTeX proof).',
      '% The source Lean statement and proof below are authoritative.',
      '\\documentclass[11pt]{article}',
      '\\usepackage{fontspec}',
      '\\usepackage{amsmath,amssymb,amsthm}',
      '\\usepackage[margin=1in]{geometry}',
      '\\begin{document}',
      '\\section*{' + escapeTex(identifier) + '}',
      '\\subsection*{Original specification}',
      escapeTex(informal||'Not provided.'),
      '\\subsection*{Mathematical statement (derived from Lean syntax)}',
      ...((preview.parts?.length>1 ? preview.parts : [{label:'Mathematical claim',math:preview.math}]).flatMap(part=>['\\noindent\\textit{' + escapeTex(part.label||'Statement') + '}\\par', '\\[\\begin{gathered}' + part.math + '\\end{gathered}\\]'])),
      '\\subsection*{Readable proof outline}',
      '\\noindent\\emph{' + escapeTex(verified?'The Lean proof is kernel verified; this outline is not.':'Proof incomplete or not independently verified. This outline is provisional.') + '}\\par',
      '\\begin{enumerate}'
    ];
    for(const step of steps){lines.push('\\item '+escapeTex(step.text)+(step.math?' \\[ '+step.math+' \\]':''));}
    if(!steps.length)lines.push('\\item No complete Lean proof is available yet.');
    lines.push('\\end{enumerate}',
      '\\subsection*{Exact formal Lean statement}',
      '\\begin{verbatim}',statement||'No Lean statement generated.','\\end{verbatim}',
      '\\subsection*{Exact formal Lean proof}',
      '\\begin{verbatim}',proof||'No Lean proof generated.','\\end{verbatim}',
      '\\subsection*{Verification and provenance}',escapeTex(verificationText));
    if(verified&&axioms?.length)lines.push('\\par Axiom dependencies: '+escapeTex(axioms.join(', '))+'.');
    lines.push('\\end{document}','');return lines.join('\n');
  }
  function result(problem) {
    const lean=String(problem?.lean||'');
    const statement=region(lean,'STATEMENT'),proof=region(lean,'PROOF'),imports=region(lean,'IMPORTS');
    const informal=String(problem?.spec||'').replace(/^# [^\n]*\n\s*/,'').trim();
    const status=problem?.status?.stage||problem?.stage||'unknown';
    const verification=problem?.verification||{};
    const verified=status==='kernel_verified'&&verification.status==='kernel_verified_semantic_audit_recorded';
    const preview=mathCandidate(statement);
    const draft=problem?.explanation;
    const generated=draft && typeof draft.statement_latex==='string' && !!draft.statement_latex.trim();
    if(generated) { preview.math=draft.statement_latex; preview.parts=[{label:'Local-model draft',math:draft.statement_latex}]; preview.kind='local-model-unreviewed-draft'; }
    const identifier=String(problem?.status?.problem||problem?.problem||'THEOREM').replace(/[^A-Za-z0-9_-]/g,'')||'THEOREM';
    const verificationText=verified
      ?'Kernel verification applies to the exact frozen Lean theorem and proof, not to this visual LaTeX rendering or proof outline.'
      :'The Lean proof is not independently verified in this record. Mathematical rendering and proof outline are provisional.';
    const steps=generated && Array.isArray(draft.proof_steps) && draft.proof_steps.length
      ? draft.proof_steps.filter(s=>s&&typeof s.text==='string' && typeof s.math==='string').slice(0,18)
      : proofSteps(proof);
    const tex=documentTex({identifier,informal,statement,proof,preview,steps,verified,verificationText,axioms:verification.axioms});
    return {identifier,statement,proof,imports,informal,verified,verificationText,
      formula:preview.math,formulaParts:preview.parts,formulaKind:preview.kind,proofSteps:steps,proofKind:generated&&draft.proof_steps?.length?'local-model-unreviewed-draft':'syntax-derived-outline',tex};
  }
  global.LeanifyLatex={result,region,escapeTex,mathCandidate,mathExpression,theoremParts,proofSteps};
})(typeof window!=='undefined'?window:globalThis);
