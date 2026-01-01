"""
Compatibility shim for QueryCursor in older tree-sitter versions.

For tree-sitter < 0.20, QueryCursor doesn't exist, but Query.matches() works.
This provides a compatibility layer.
"""
try:
    from tree_sitter import QueryCursor
except ImportError:
    # QueryCursor doesn't exist, create a compatibility class
    from tree_sitter import Query
    
    class QueryCursor:
        """Compatibility shim for QueryCursor using Query.matches() directly."""
        def __init__(self, query: Query):
            self.query = query
        
        def matches(self, node):
            """Get matches using Query.matches() directly."""
            return self.query.matches(node)
        
        def captures(self, node):
            """Get captures - convert matches to captures format."""
            matches = self.query.matches(node)
            if not matches:
                return {}
            
            # Convert matches format to captures format
            # matches: [(pattern_index, {capture_name: [nodes]})]
            # captures: {capture_name: [nodes]}
            captures = {}
            for pattern_index, capture_dict in matches:
                for capture_name, nodes in capture_dict.items():
                    if capture_name not in captures:
                        captures[capture_name] = []
                    captures[capture_name].extend(nodes)
            return captures

