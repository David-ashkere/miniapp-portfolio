import { useEffect, useRef, useState } from 'react';
import { categories, projects } from '../data/projects';
import type { Category, Project } from '../data/projects';
import { CaseDialog } from './CaseDialog';

function categoryFromUrl(): Category {
  const value = new URLSearchParams(location.search).get('category');
  return categories.find(({ id }) => id === value)?.id ?? 'all';
}

export function ProjectGallery() {
  const [category, setCategory] = useState(categoryFromUrl);
  const [selection, setSelection] = useState<{ project: Project } | null>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const filters = useRef<HTMLDivElement>(null);
  const visible = category === 'all' ? projects : projects.filter((project) => project.category === category);

  useEffect(() => {
    const sync = () => setCategory(categoryFromUrl());
    window.addEventListener('popstate', sync);
    return () => window.removeEventListener('popstate', sync);
  }, []);

  function chooseCategory(next: Category) {
    if (category === next) return;
    const url = new URL(location.href);
    if (next === 'all') url.searchParams.delete('category');
    else url.searchParams.set('category', next);
    history.pushState(null, '', url);
    setCategory(next);
  }

  function closeProject() {
    const trigger = opener.current;
    if (trigger?.isConnected && trigger.getClientRects().length) trigger.focus();
    else filters.current?.querySelector<HTMLButtonElement>('[aria-pressed="true"]')?.focus();
  }

  return (
    <section id="projects" className="projects" aria-labelledby="projects-title">
      <div className="section-head">
        <h2 id="projects-title">Проекты</h2>
        <div ref={filters} className="filters" role="group" aria-label="Фильтр проектов">
          {categories.map(({ id, label }) => (
            <button type="button" key={id} aria-controls="catalog" aria-pressed={category === id} onClick={() => chooseCategory(id)}>{label}</button>
          ))}
        </div>
      </div>
      <p className="sr-only" role="status">Проектов в подборке: {visible.length}</p>
      <div id="catalog" key={category} className="catalog" data-single={visible.length === 1}>
        {visible.map((project) => (
          <article key={project.id} className="project">
            <p className="project-status">{project.status}</p>
            <h3>
              <button type="button" className="case-trigger" aria-haspopup="dialog" aria-controls="case-dialog" onClick={(event) => {
                opener.current = event.currentTarget;
                setSelection({ project });
              }}>
                {project.title} <span aria-hidden="true">↗</span>
              </button>
            </h3>
            <p className="project-summary">{project.summary}</p>
            <p className="project-stack">{project.stack.join(' · ')}</p>
          </article>
        ))}
      </div>
      <CaseDialog selection={selection} onClose={closeProject} />
    </section>
  );
}
