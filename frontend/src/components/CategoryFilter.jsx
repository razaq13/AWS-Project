export default function CategoryFilter({
  categories,
  selectedCategory,
  onSelectCategory,
}) {
  return (
    <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
      {categories.map((category) => {
        const isActive = selectedCategory === category;
        return (
          <button
            key={category}
            type="button"
            onClick={() => onSelectCategory(category)}
            className={`px-4 py-2 rounded-full text-sm font-semibold whitespace-nowrap transition border ${
              isActive
                ? "bg-brand-500 text-white border-brand-500 shadow-sm"
                : "bg-white text-slate-700 border-slate-200 hover:border-brand-300 hover:text-brand-600"
            }`}
          >
            {category}
          </button>
        );
      })}
    </div>
  );
}
