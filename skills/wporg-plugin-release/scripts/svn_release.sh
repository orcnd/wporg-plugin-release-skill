#!/usr/bin/env bash
# Stage a WordPress.org plugin release in an SVN working copy. Never commits unless --commit is given,
# and then only after you type "yes".
#
# Usage: svn_release.sh [--commit] PLUGIN_DIR SVN_DIR
#   PLUGIN_DIR  your source folder (git checkout); main file <slug>.php and readme.txt at its root
#   SVN_DIR     a checkout of https://plugins.svn.wordpress.org/<slug>  (svn co <url> SVN_DIR)
# Environment:
#   SVN_USER    optional WordPress.org username for the commit (case sensitive). Never put a password
#               anywhere: svn asks once and stores it in the system keychain / auth cache.
#   ASSETS_DIR  folder with banner/icon/screenshot images and blueprints/ (default PLUGIN_DIR/.wordpress-org)
# Files kept out of trunk: everything listed in PLUGIN_DIR/.distignore if it exists, else the defaults below.
#
# What it does, in order (the same steps as the Plugin Handbook "Using Subversion" page):
#   1. reads the version from readme.txt "Stable tag" and refuses if it differs from the plugin header Version
#   2. svn update; refuses if tags/<version> already exists or the working copy has local changes
#   3. mirrors PLUGIN_DIR into trunk/ (rsync --delete, .svn kept), svn add new files, svn rm missing ones
#   4. copies images to the top-level assets/ folder (never trunk/assets) and sets svn:mime-type
#   5. svn cp trunk tags/<version>
#   6. prints svn status and the commit command
set -euo pipefail

commit=0
if [ "${1:-}" = "--commit" ]; then commit=1; shift; fi
[ $# -eq 2 ] || { sed -n '2,12p' "$0" >&2; exit 2; }
src=$(cd "$1" && pwd)
svn_dir=$(cd "$2" && pwd)
slug=$(basename "$src")
main="$src/$slug.php"
assets_dir=${ASSETS_DIR:-"$src/.wordpress-org"}

die() { echo "release: $*" >&2; exit 1; }
command -v svn >/dev/null || die "svn is not installed"
command -v rsync >/dev/null || die "rsync is not installed"
[ -f "$main" ] || die "$main not found (the main file must be named after the slug)"
[ -f "$src/readme.txt" ] || die "readme.txt not found in $src"
[ -d "$svn_dir/.svn" ] || die "$svn_dir is not an svn working copy (svn co https://plugins.svn.wordpress.org/$slug $svn_dir)"

version=$(sed -n 's/^Stable tag:[[:space:]]*//p' "$src/readme.txt" | head -1 | tr -d '\r[:space:]')
header=$(sed -n 's/^[[:space:]/*#@]*Version:[[:space:]]*//p' "$main" | head -1 | tr -d '\r[:space:]')
[ -n "$version" ] || die "no Stable tag in readme.txt"
[ "$version" != "trunk" ] || die "Stable tag must be a version, not trunk"
[ "$version" = "$header" ] || die "readme Stable tag $version differs from $slug.php Version $header; bump both"

here=$(cd "$(dirname "$0")" && pwd)
if command -v python3 >/dev/null && [ -f "$here/readme_check.py" ]; then
	python3 "$here/readme_check.py" "$src" || die "readme_check failed; fix readme.txt first"
fi

url=$(svn info --show-item url "$svn_dir")
case "$url" in */"$slug" | */"$slug"/) ;; *) die "$svn_dir points at $url, expected .../$slug" ;; esac

svn update -q --non-interactive "$svn_dir"
[ -z "$(svn status -q "$svn_dir")" ] || die "$svn_dir has uncommitted changes; commit or revert them first"
[ ! -e "$svn_dir/tags/$version" ] || die "tags/$version already exists; bump the version"
mkdir -p "$svn_dir/trunk" "$svn_dir/tags" "$svn_dir/assets"

# 3. trunk = only the files the plugin needs
excludes=(--exclude .svn)
if [ -f "$src/.distignore" ]; then
	while IFS= read -r line; do
		line=${line%$'\r'}
		case "$line" in '' | \#*) continue ;; esac
		excludes+=(--exclude "$line")
	done <"$src/.distignore"
	excludes+=(--exclude .distignore)
else
	for p in .git .github .gitignore .gitattributes .distignore .editorconfig .wordpress-org .DS_Store \
		node_modules tests test bin scratch verify docs dist '*.zip' '*.log' \
		phpunit.xml phpunit.xml.dist phpcs.xml phpcs.xml.dist .phpcs.xml.dist package-lock.json \
		composer.lock package.json .eslintrc .eslintrc.js .eslintrc.json .prettierrc .nvmrc .stylelintrc.json README.md CHANGELOG.md UNRELEASED.md CLAUDE.md AGENTS.md .claude .cursor; do
		excludes+=(--exclude "$p")
	done
fi
rsync -a --delete "${excludes[@]}" "$src/" "$svn_dir/trunk/"

# agent and tooling files must never be published
bad=$(find "$svn_dir/trunk" -path '*/.svn' -prune -o \( -iname 'CLAUDE*.md' -o -iname 'AGENTS.md' -o -name '.claude' \
	-o -name '.env' -o -name '*.zip' \) -print)
[ -z "$bad" ] || die "refusing, these must not go to SVN: $bad"

# 4. listing images and the Playground blueprint go to the top-level assets/ folder
if [ -d "$assets_dir" ]; then
	rsync -a --exclude .svn --exclude .DS_Store "$assets_dir/" "$svn_dir/assets/"
fi

cd "$svn_dir"
svn add -q --force trunk assets
svn status trunk assets | sed -n 's/^!  *//p' | while IFS= read -r gone; do svn rm -q "$gone"; done
for f in assets/*; do
	[ -f "$f" ] || continue
	case "$f" in
	*.png) svn propset -q svn:mime-type image/png "$f" ;;
	*.jpg | *.jpeg) svn propset -q svn:mime-type image/jpeg "$f" ;;
	*.gif) svn propset -q svn:mime-type image/gif "$f" ;;
	*.svg) svn propset -q svn:mime-type image/svg+xml "$f" ;;
	esac
done

# 5. the tag is a copy of trunk, never a separate upload
svn cp -q trunk "tags/$version"

svn status
user_flag=()
[ -n "${SVN_USER:-}" ] && user_flag=(--username "$SVN_USER")
echo
echo "Staged $slug $version in $svn_dir. Nothing is committed."
echo "Review the list above, then commit:"
echo "  cd $svn_dir && svn ci -m \"Release $version\"${SVN_USER:+ --username $SVN_USER}"

if [ "$commit" = 1 ]; then
	printf 'Commit and publish %s %s to every site now? Type yes: ' "$slug" "$version"
	read -r answer
	[ "$answer" = "yes" ] || die "not committed"
	svn ci -m "Release $version" ${user_flag[@]+"${user_flag[@]}"}
fi
