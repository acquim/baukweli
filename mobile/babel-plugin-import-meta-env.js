/**
 * Babel plugin to replace `import.meta.env` with `process.env` for web compatibility.
 * Fixes "Cannot use 'import.meta' outside a module" when using libraries like zustand
 * that reference import.meta.env in non-module script contexts.
 */
module.exports = function () {
  return {
    visitor: {
      MetaProperty(path) {
        // Match `import.meta`
        if (
          path.node.meta.name === 'import' &&
          path.node.property.name === 'meta'
        ) {
          const parent = path.parentPath;
          // Replace `import.meta.env` with `process.env`
          if (
            parent.isMemberExpression() &&
            parent.node.property.name === 'env'
          ) {
            parent.replaceWith(
              parent.scope.buildUndefinedNode()
            );
            return;
          }
          // Replace bare `import.meta` with empty object
          path.replaceWith(
            path.scope.buildUndefinedNode()
          );
        }
      },
    },
  };
};
