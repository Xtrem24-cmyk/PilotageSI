import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  erreur: Error | null;
}

/** Affiche un message lisible au lieu d'une page blanche si un composant plante. */
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { erreur: null };

  static getDerivedStateFromError(erreur: Error): State {
    return { erreur };
  }

  componentDidCatch(erreur: Error, info: ErrorInfo) {
    console.error("Erreur de rendu :", erreur, info.componentStack);
  }

  render() {
    if (this.state.erreur) {
      return (
        <div className="m-8 rounded-md border border-red-200 bg-red-50 p-6">
          <h2 className="text-lg font-semibold text-red-800">Une erreur est survenue</h2>
          <p className="mt-2 text-sm text-red-700">{this.state.erreur.message}</p>
          <button
            type="button"
            onClick={() => this.setState({ erreur: null })}
            className="mt-4 rounded-md border border-red-300 bg-white px-3 py-1.5 text-sm text-red-700 hover:bg-red-100"
          >
            Réessayer
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
