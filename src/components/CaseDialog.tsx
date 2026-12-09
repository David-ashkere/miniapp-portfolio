import { useEffect, useRef } from 'react';
import type { MouseEvent } from 'react';
import { documentRepository } from '../data/projects';
import type { Project } from '../data/projects';

export function CaseDialog({ selection, onClose }: { selection: { project: Project } | null; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const pressedBackdrop = useRef(false);
  const project = selection?.project;

  useEffect(() => {
    const element = dialog.current;
    if (selection && element && !element.open) {
      pressedBackdrop.current = false;
      element.setAttribute('closedby', 'any');
      element.showModal();
      element.scrollTop = 0;
    }
  }, [selection]);

  function isBackdrop(event: MouseEvent<HTMLDialogElement>) {
    const element = event.currentTarget;
    if ('closedBy' in HTMLDialogElement.prototype || event.target !== element) return false;
    const bounds = element.getBoundingClientRect();
    return event.clientX < bounds.left || event.clientX > bounds.right ||
      event.clientY < bounds.top || event.clientY > bounds.bottom;
  }

  return (
    <dialog
      ref={dialog} id="case-dialog" aria-labelledby="case-title"
      onClose={(event) => { if (!event.currentTarget.open) onClose(); }}
      onPointerDown={(event) => { pressedBackdrop.current = isBackdrop(event); }}
      onClick={(event) => {
        if (pressedBackdrop.current && isBackdrop(event)) event.currentTarget.close();
        pressedBackdrop.current = false;
      }}
    >
      {project && (
        <div className="case">
          <div className="case-top">
            <p className="project-status">{project.status}</p>
            <form method="dialog"><button className="close" type="submit" autoFocus aria-label="Закрыть разбор">×</button></form>
          </div>
          <h2 id="case-title">{project.title}</h2>
          <dl className="case-sections">
            <div><dt>Контекст</dt><dd>{project.context}</dd></div>
            <div><dt>Решение</dt><dd>{project.approach}</dd></div>
            <div><dt>Результат</dt><dd>{project.result}</dd></div>
          </dl>
          {project.id === 'document-check' && <a className="text-link" href={documentRepository}>Открытый пример проверки документов ↗</a>}
        </div>
      )}
    </dialog>
  );
}
