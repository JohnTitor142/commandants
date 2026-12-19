// Recrutement (pur, testé) : quelle recrue annuler quand on clique droit sur la carte d'un type.
/** Rang, dans la file de recrutement, de la DERNIÈRE recrue de ce type (la plus récente), -1 s'il n'y en a pas. */
export function lastQueued(queue, kind) {
  return queue.lastIndexOf(kind);
}
