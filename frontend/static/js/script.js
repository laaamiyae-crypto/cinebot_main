document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const themeToggle = document.getElementById('themeToggle');
    const htmlElement = document.documentElement;
    const chatForm = document.getElementById('chatForm');
    const userInput = document.getElementById('userInput');
    const chatBox = document.getElementById('chatBox');
    const movieGrid = document.getElementById('movieGrid');
    const emptyState = document.getElementById('emptyState');
    const loadingIndicator = document.getElementById('loadingIndicator');
    const sendBtn = document.getElementById('sendBtn');
    const watchlistBtn = document.getElementById('watchlistBtn');
    
    // Modal Elements
    const modal = document.getElementById('movieModal');
    const closeModalBtn = document.getElementById('closeModal');
    
    // State
    let chatHistory = [];

    // Theme Initialization
    if (localStorage.theme === 'dark' || (!('theme' in localStorage) && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
        htmlElement.classList.add('dark');
    } else {
        htmlElement.classList.remove('dark');
    }

    // Theme Toggle
    themeToggle.addEventListener('click', () => {
        htmlElement.classList.toggle('dark');
        localStorage.theme = htmlElement.classList.contains('dark') ? 'dark' : 'light';
    });

    // Handle Form Submit
    chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const message = userInput.value.trim();
        if (!message) return;

        // Add user message to UI
        appendMessage('user', message);
        userInput.value = '';
        
        // Show loading state
        sendBtn.disabled = true;
        showTypingIndicator();
        movieGrid.innerHTML = '';
        emptyState.classList.add('hidden');
        loadingIndicator.classList.remove('hidden');
        loadingIndicator.classList.add('flex');

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: message, history: chatHistory })
            });

            const data = await response.json();
            if (!response.ok) {
                const messageText = data?.error || 'API Error';
                throw new Error(messageText);
            }
            
            // Remove typing indicator
            removeTypingIndicator();
            
            // Update history with returned history (which includes tool calls and results)
            if (data.history) {
                chatHistory = data.history;
            } else {
                // Fallback for compatibility
                chatHistory.push({ role: "user", content: message });
                if (data.response) {
                    chatHistory.push({ role: "assistant", content: data.response });
                }
            }
            
            // Add bot message
            if (data.response) {
                appendMessage('bot', data.response);
            }

            // Render movies
            loadingIndicator.classList.add('hidden');
            loadingIndicator.classList.remove('flex');
            
            if (data.movies && data.movies.length > 0) {
                renderMovies(data.movies);
            } else if (!data.movies || data.movies.length === 0) {
                // If there are no movies returned for a query but we got a response
                emptyState.classList.remove('hidden');
                emptyState.innerHTML = '<div class="bg-slate-200 dark:bg-slate-800 p-8 rounded-full shadow-inner"><i class="fa-regular fa-face-smile text-6xl text-slate-400 dark:text-slate-500"></i></div><p class="text-lg font-medium text-slate-500 dark:text-slate-400">I am here to chat or find movies for you!</p>';
            }

        } catch (error) {
            console.error(error);
            removeTypingIndicator();
            appendMessage('bot', `Sorry, ${error.message}`);
            loadingIndicator.classList.add('hidden');
            loadingIndicator.classList.remove('flex');
            emptyState.classList.remove('hidden');
        } finally {
            sendBtn.disabled = false;
            userInput.focus();
        }
    });

    function appendMessage(sender, text) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `p-4 max-w-[90%] text-sm shadow-sm animate-fade-in ${
            sender === 'user' 
                ? 'user-msg self-end rounded-2xl rounded-br-sm ml-auto font-medium' 
                : 'glass-card self-start rounded-2xl rounded-tl-sm border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200'
        }`;
        
        // Simple markdown parsing for bold
        let formattedText = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        formattedText = formattedText.replace(/\n/g, '<br>');

        msgDiv.innerHTML = `<p class="leading-relaxed">${formattedText}</p>`;
        chatBox.appendChild(msgDiv);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    function showTypingIndicator() {
        const div = document.createElement('div');
        div.id = 'typingIndicator';
        div.className = 'glass-card p-4 rounded-2xl rounded-tl-sm self-start shadow-sm typing-indicator border border-slate-200 dark:border-slate-700';
        div.innerHTML = '<span></span><span></span><span></span>';
        chatBox.appendChild(div);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    function removeTypingIndicator() {
        const el = document.getElementById('typingIndicator');
        if (el) el.remove();
    }

    function renderMovies(movies) {
        movieGrid.innerHTML = '';
        if (movies.length === 0) return;
        
        movies.forEach((m, index) => {
            const poster = m.poster_path 
                ? `https://image.tmdb.org/t/p/w500${m.poster_path}` 
                : 'https://placehold.co/500x750/1e293b/888888?text=No+Poster';
            
            let ratingColor = 'bg-slate-500';
            if (m.rating >= 7.5) ratingColor = 'bg-green-500';
            else if (m.rating >= 6.0) ratingColor = 'bg-yellow-500';
            else if (m.rating > 0) ratingColor = 'bg-red-500';

            const card = document.createElement('div');
            card.className = 'movie-card relative bg-white dark:bg-slate-800 rounded-xl overflow-hidden cursor-pointer flex flex-col group border border-slate-200 dark:border-slate-700 animate-fade-in';
            card.style.animationDelay = `${index * 0.05}s`;
            card.onclick = () => fetchMovieDetails(m.id);
            
            card.innerHTML = `
                <div class="relative pb-[150%] overflow-hidden bg-slate-200 dark:bg-slate-700">
                    <img src="${poster}" alt="${m.title}" loading="lazy" class="absolute inset-0 w-full h-full object-cover transition-transform duration-700 group-hover:scale-110">
                    <div class="absolute inset-0 bg-gradient-to-t from-slate-900/90 via-slate-900/20 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300"></div>
                    
                    <div class="absolute top-2 right-2 ${ratingColor} text-white text-xs font-bold px-2 py-1 rounded-full shadow-lg z-10">
                        ${m.rating > 0 ? m.rating.toFixed(1) : 'NR'}
                    </div>
                    
                    <div class="absolute bottom-0 left-0 right-0 p-4 translate-y-4 opacity-0 group-hover:translate-y-0 group-hover:opacity-100 transition-all duration-300 z-10 text-white flex justify-center">
                        <span class="text-xs font-semibold bg-white/20 backdrop-blur-md px-3 py-1.5 rounded-full uppercase tracking-wider">View Details</span>
                    </div>
                </div>
                <div class="p-3.5 flex-1 flex flex-col justify-between z-10 bg-white dark:bg-slate-800 relative">
                    <div>
                        <h3 class="font-bold text-sm leading-tight mb-1 truncate text-slate-900 dark:text-white" title="${m.title}">${m.title}</h3>
                        <p class="text-xs font-medium text-slate-500 dark:text-slate-400">${m.year || 'Unknown'}</p>
                    </div>
                </div>
            `;
            movieGrid.appendChild(card);
        });
    }

    async function fetchMovieDetails(id) {
        try {
            // fetch data
            const response = await fetch(`/api/movie/${id}`);
            const data = await response.json();
            
            if(data.error) {
                alert("Movie details not found");
                return;
            }
            openModal(data);
        } catch (error) {
            console.error(error);
        }
    }

    function openModal(movie) {
        document.getElementById('modalTitle').textContent = movie.title;
        document.getElementById('modalYear').textContent = movie.year;
        document.getElementById('modalRuntime').textContent = movie.runtime ? `${movie.runtime} min` : '';
        document.getElementById('modalOverview').textContent = movie.overview || 'No overview available.';
        document.getElementById('modalDirector').textContent = movie.director || 'N/A';
        
        let castStr = movie.cast && movie.cast.length > 0 ? movie.cast.map(c => c.name).join(', ') : 'N/A';
        document.getElementById('modalCast').textContent = castStr;

        const ratingEl = document.getElementById('modalRating');
        ratingEl.textContent = movie.rating > 0 ? movie.rating.toFixed(1) : 'NR';
        ratingEl.className = `text-white px-2.5 py-1 rounded text-xs font-bold shadow-sm ${movie.rating >= 7.5 ? 'bg-green-500' : movie.rating >= 6 ? 'bg-yellow-500' : 'bg-red-500'}`;

        const posterEl = document.getElementById('modalPoster');
        posterEl.src = movie.poster_path ? `https://image.tmdb.org/t/p/w500${movie.poster_path}` : 'https://placehold.co/500x750/1e293b/888888?text=No+Poster';

        const genresEl = document.getElementById('modalGenres');
        genresEl.innerHTML = '';
        if (movie.genres && movie.genres.length > 0) {
            movie.genres.forEach(g => {
                const span = document.createElement('span');
                span.className = 'bg-indigo-50 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400 text-xs font-medium px-2.5 py-1 rounded border border-indigo-100 dark:border-indigo-800/50';
                span.textContent = g;
                genresEl.appendChild(span);
            });
        }

        const trailerContainer = document.getElementById('modalTrailerContainer');
        trailerContainer.innerHTML = '';
        
        if (movie.trailer_url) {
            trailerContainer.innerHTML += `
                <a href="${movie.trailer_url}" target="_blank" class="inline-flex items-center justify-center space-x-2 bg-gradient-to-r from-red-600 to-red-500 hover:from-red-700 hover:to-red-600 text-white font-medium py-2.5 px-6 rounded-lg transition shadow-lg shadow-red-500/30 hover:scale-105 active:scale-95 flex-1 sm:flex-none">
                    <i class="fa-solid fa-play text-sm"></i>
                    <span>Watch Trailer</span>
                </a>
            `;
        } else {
            trailerContainer.innerHTML += `
                <span class="inline-flex items-center justify-center space-x-2 bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 font-medium py-2.5 px-6 rounded-lg border border-slate-200 dark:border-slate-700 cursor-not-allowed flex-1 sm:flex-none">
                    <i class="fa-solid fa-video-slash text-sm"></i>
                    <span>No Trailer</span>
                </span>
            `;
        }
        
        // Add Watchlist Button
        const wlBtn = document.createElement('button');
        wlBtn.className = "inline-flex items-center justify-center space-x-2 bg-indigo-100 dark:bg-indigo-900/30 hover:bg-indigo-200 dark:hover:bg-indigo-800/50 text-indigo-700 dark:text-indigo-300 font-medium py-2.5 px-6 rounded-lg transition border border-indigo-200 dark:border-indigo-700 flex-1 sm:flex-none hover:scale-105 active:scale-95";
        wlBtn.innerHTML = `<i class="fa-solid fa-plus text-sm"></i><span>Add to Watchlist</span>`;
        wlBtn.onclick = () => addToWatchlist(movie);
        trailerContainer.appendChild(wlBtn);

        // Show Modal
        modal.classList.remove('hidden');
        // trigger animation
        requestAnimationFrame(() => {
            modal.classList.remove('opacity-0');
            modal.querySelector('div').classList.remove('scale-95');
            modal.querySelector('div').classList.add('scale-100');
        });
    }

    closeModalBtn.addEventListener('click', closeModal);
    modal.addEventListener('click', (e) => {
        if (e.target === modal) closeModal();
    });

    function closeModal() {
        modal.classList.add('opacity-0');
        modal.querySelector('div').classList.remove('scale-100');
        modal.querySelector('div').classList.add('scale-95');
        setTimeout(() => {
            modal.classList.add('hidden');
        }, 300);
    }

    // --- Watchlist Logic ---
    async function addToWatchlist(movie) {
        try {
            const response = await fetch('/api/watchlist', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    action: 'add',
                    movie_id: movie.id,
                    movie_title: movie.title,
                    poster_path: movie.poster_path,
                    rating: movie.rating
                })
            });
            const data = await response.json();
            if(data.success) {
                alert("✅ " + data.message);
            } else {
                alert("ℹ️ " + data.message);
            }
        } catch (error) {
            console.error(error);
        }
    }

    watchlistBtn.addEventListener('click', async () => {
        emptyState.classList.add('hidden');
        loadingIndicator.classList.remove('hidden');
        loadingIndicator.classList.add('flex');
        movieGrid.innerHTML = '';
        
        try {
            const response = await fetch('/api/watchlist');
            const data = await response.json();
            
            loadingIndicator.classList.add('hidden');
            loadingIndicator.classList.remove('flex');
            
            const allMovies = [...(data.to_watch || []), ...(data.watched || [])];
            
            if(allMovies.length > 0) {
                renderMovies(allMovies);
                appendMessage('bot', `Here is your watchlist! You have **${data.total_to_watch}** movies to watch, and **${data.total_watched}** already watched.`);
            } else {
                emptyState.classList.remove('hidden');
                emptyState.innerHTML = '<div class="bg-slate-200 dark:bg-slate-800 p-8 rounded-full shadow-inner"><i class="fa-solid fa-bookmark text-6xl text-slate-400 dark:text-slate-500"></i></div><p class="text-lg font-medium text-slate-500 dark:text-slate-400">Your watchlist is empty.</p>';
            }
        } catch(e) {
            console.error(e);
            loadingIndicator.classList.add('hidden');
            loadingIndicator.classList.remove('flex');
        }
    });
});
